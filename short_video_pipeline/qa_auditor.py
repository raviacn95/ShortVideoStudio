from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import subprocess
from PIL import Image

try:
    from .audio_mixer import measure_loudness
    from .config import PipelineConfig
except (ImportError, ValueError):
    from audio_mixer import measure_loudness
    from config import PipelineConfig


@dataclass
class QAReport:
    passed: bool
    duration_s: float
    duplicate_ratio: float
    lufs: float
    true_peak_dbtp: float
    reasons: list[str]


def _probe_video_duration(mp4_path: Path) -> float:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(mp4_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return float(res.stdout.strip())


def _dhash(img_path: Path, hash_size: int = 8) -> int:
    with Image.open(img_path) as im:
        gray = im.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
        pixels = list(gray.getdata())
    bits = 0
    for row in range(hash_size):
        offset = row * (hash_size + 1)
        for col in range(hash_size):
            left = pixels[offset + col]
            right = pixels[offset + col + 1]
            bits = (bits << 1) | (1 if left > right else 0)
    return bits


def _hamming_dist(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def run_post_render_qa(mp4_path: Path, cfg: PipelineConfig) -> QAReport:
    reasons: list[str] = []
    dur = _probe_video_duration(mp4_path)

    # Extract keyframes across start, 25%, 50%, 75%, near-end
    fractions = [0.02, 0.25, 0.50, 0.75, 0.96]
    hashes: list[int] = []
    for idx, frac in enumerate(fractions):
        ts = max(0.0, min(dur - 0.1, dur * frac))
        kf_path = cfg.job_dir / "qa" / f"kf_{idx}.jpg"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-ss",
                f"{ts:.3f}",
                "-i",
                str(mp4_path),
                "-frames:v",
                "1",
                "-q:v",
                "2",
                str(kf_path),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        hashes.append(_dhash(kf_path))

    # Count near-identical pairs (Hamming distance <= 5 out of 64 bits)
    total_pairs = 0
    dup_pairs = 0
    for i in range(len(hashes)):
        for j in range(i + 1, len(hashes)):
            total_pairs += 1
            if _hamming_dist(hashes[i], hashes[j]) <= 5:
                dup_pairs += 1

    dup_ratio = (dup_pairs / total_pairs) if total_pairs else 0.0
    if dup_ratio > cfg.max_duplicate_keyframe_ratio:
        reasons.append(
            f"Duplicate keyframe ratio {dup_ratio:.2f} exceeds max {cfg.max_duplicate_keyframe_ratio:.2f}"
        )

    loud = measure_loudness(mp4_path)
    lufs = loud["input_i"]
    tp = loud["input_tp"]

    if not (-17.5 <= lufs <= -11.0):
        reasons.append(f"Integrated loudness {lufs:.1f} LUFS outside target ~-14 LUFS window")
    if tp > cfg.true_peak_dbtp + 1.0:
        reasons.append(f"True peak {tp:.1f} dBTP exceeds limit {cfg.true_peak_dbtp:.1f} dBTP")

    return QAReport(
        passed=len(reasons) == 0,
        duration_s=dur,
        duplicate_ratio=dup_ratio,
        lufs=lufs,
        true_peak_dbtp=tp,
        reasons=reasons,
    )
