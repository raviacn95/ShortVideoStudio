"""CPU talking still for machines with no NVIDIA GPU.

YuNet (opencv/opencv_zoo @ 48b10fa505aeb51fbd127fc60a5c660040e823b7, Apache-2.0)
finds the mouth. Loudness opens it. MuseTalk's CUDA weights are not used.
"""
from __future__ import annotations

import subprocess
import tempfile
import urllib.request
import wave
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from studio.ffmpeg import ffmpeg_bin, run

YUNET_PIN = "48b10fa505aeb51fbd127fc60a5c660040e823b7"
_YUNET_URL = (
    "https://github.com/opencv/opencv_zoo/raw/"
    f"{YUNET_PIN}/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
)


def frame_gains(samples: np.ndarray, sample_rate: int, fps: int, frames: int) -> np.ndarray:
    hop = max(1, sample_rate // fps)
    gains = np.zeros(frames, np.float32)
    for i in range(frames):
        chunk = samples[i * hop:(i + 1) * hop]
        gains[i] = float(np.sqrt(np.mean(chunk * chunk))) if chunk.size else 0.0
    peak = float(np.percentile(gains, 95)) or 1.0
    return np.clip(gains / peak, 0.0, 1.0)


def yunet_path(root: Path) -> Path:
    dest = root / "models" / "face" / "face_detection_yunet_2023mar.onnx"
    if not (dest.is_file() and dest.stat().st_size > 100_000):
        dest.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(_YUNET_URL, dest)
    return dest


def cover_9x16(src: Path, dest: Path, width: int = 1080, height: int = 1920) -> None:
    im = Image.open(src).convert("RGB")
    scale = max(width / im.width, height / im.height)
    resized = im.resize((round(im.width * scale), round(im.height * scale)), Image.Resampling.LANCZOS)
    left = (resized.width - width) // 2
    top = max(0, (resized.height - height) // 2 - resized.height // 10)
    dest.parent.mkdir(parents=True, exist_ok=True)
    resized.crop((left, top, left + width, top + height)).save(dest)


def _mouth(model: Path, frame: np.ndarray) -> tuple[float, float, float] | None:
    h, w = frame.shape[:2]
    det = cv2.FaceDetectorYN.create(str(model), "", (w, h), 0.6, 0.3, 5000)
    _, faces = det.detect(frame)
    if faces is None or len(faces) == 0:
        return None
    face = max(faces, key=lambda row: float(row[2] * row[3]))
    cx = (float(face[10]) + float(face[12])) / 2
    cy = (float(face[11]) + float(face[13])) / 2
    return cx, cy, max(8.0, abs(float(face[12]) - float(face[10])))


def _open_mouth(frame: np.ndarray, base_y: np.ndarray, mouth: tuple[float, float, float], gain: float) -> np.ndarray:
    h, w = frame.shape[:2]
    cx, cy, width = mouth
    rx, ry = width * 0.85, width * 0.7
    yy, xx = np.mgrid[0:h, 0:w]
    ell = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
    weight = np.clip(1.0 - ell, 0.0, 1.0) ** 2
    shift = np.where(yy >= cy, 1.0, -0.35) * (gain * width * 0.55) * weight
    map_y = (base_y - shift).astype(np.float32)
    map_x = xx.astype(np.float32)
    return cv2.remap(frame, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def render_talking_clip(face: Path, audio: Path, dest: Path, seconds: float = 4.0, fps: int = 25) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    still_path = dest.with_name(dest.stem + "_still.jpg")
    cover_9x16(face, still_path)
    frames = max(int(round(seconds * fps)), fps)
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "voice.wav"
        run(["-t", f"{seconds:.3f}", "-i", str(audio), "-ac", "1", "-ar", "16000", str(wav)])
        with wave.open(str(wav)) as handle:
            samples = np.frombuffer(handle.readframes(handle.getnframes()), np.int16).astype(np.float32) / 32768.0
            rate = handle.getframerate()
        gains = frame_gains(samples, rate, fps, frames)
        rgb = np.array(Image.open(still_path).convert("RGB"))
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        mouth = _mouth(yunet_path(root), bgr)
        if mouth is None:
            raise RuntimeError("cpu talk refused: no face found in the host still")
        base_y = np.mgrid[0:bgr.shape[0], 0:bgr.shape[1]][0]
        proc = subprocess.Popen(
            [ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error",
             "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{bgr.shape[1]}x{bgr.shape[0]}", "-r", str(fps), "-i", "pipe:0",
             "-i", str(wav), "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-shortest", str(dest)],
            stdin=subprocess.PIPE,
        )
        assert proc.stdin is not None
        for gain in gains:
            proc.stdin.write(_open_mouth(bgr, base_y, mouth, float(gain)).tobytes())
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError(f"cpu talk encode failed for {dest.name}")
