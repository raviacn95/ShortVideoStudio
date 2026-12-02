"""One Chhath ghat. The camera moves; the woman, sari, and river stay."""
from __future__ import annotations

import json
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from studio.ffmpeg import ffmpeg_bin, run
from studio.learner import guide, record

ROOT = Path(__file__).resolve().parents[2]
JOB = ROOT / "jobs" / "chhath"
RETAIN = JOB / "doc" / "retain"
W, H, FPS = 1080, 1920, 30
FONT = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 42)
# Camera keeps moving toward the next subject instead of cutting worlds.
BEATS = [
    (0, 2, (540, 1500, 1.85)),
    (3, 4, (640, 1560, 2.15)),
    (5, 7, (780, 1320, 1.6)),
    (8, 11, (560, 1140, 1.8)),
    (12, 14, (540, 1240, 1.25)),
    (15, 19, (540, 980, 1.08)),
]


def _spans() -> list[tuple[str, float, float]]:
    rows = []
    cursor = 0.0
    for path in sorted(RETAIN.glob("[0-9][0-9].wav")):
        with wave.open(str(path)) as handle:
            seconds = handle.getnframes() / handle.getframerate()
        text = path.with_suffix(".txt").read_text(encoding="utf-8").strip()
        rows.append((text, cursor, cursor + seconds + 0.18))
        cursor += seconds + 0.18
    if len(rows) < 7:
        raise RuntimeError("chhath narration missing")
    return rows


def _lerp(a: float, b: float, u: float) -> float:
    u = u * u * (3 - 2 * u)
    return a + (b - a) * u


def _cam(index_at: int, frac: float) -> tuple[float, float, float]:
    beat = 0
    for i, (start, end, _cam) in enumerate(BEATS):
        if start <= index_at <= end:
            beat = i
            break
    ax, ay, az = BEATS[beat][2]
    if beat + 1 < len(BEATS) and index_at == BEATS[beat][1]:
        bx, by, bz = BEATS[beat + 1][2]
        return _lerp(ax, bx, frac), _lerp(ay, by, frac), _lerp(az, bz, frac)
    return ax, ay, az


def _sky(progress: float) -> tuple[int, int, int]:
    if progress < 0.42:
        return _mix((214, 96, 48), (18, 24, 48), progress / 0.42)
    if progress < 0.68:
        return (10, 16, 32)
    return _mix((10, 16, 32), (255, 156, 72), (progress - 0.68) / 0.32)


def _mix(a: tuple[int, int, int], b: tuple[int, int, int], u: float) -> tuple[int, int, int]:
    u = min(1.0, max(0.0, u))
    return tuple(int(a[i] + (b[i] - a[i]) * u) for i in range(3))  # type: ignore[return-value]


def _project(wx: float, wy: float, cam: tuple[float, float, float], drift: float, speed: float) -> tuple[float, float]:
    cx, cy, zoom = cam
    return (wx - cx) * zoom + W / 2 + drift * speed, (wy - cy) * zoom + H / 2


def _frame(progress: float, cam: tuple[float, float, float], drift: float, caption: str) -> Image.Image:
    image = Image.new("RGB", (W, H), _sky(progress))
    draw = ImageDraw.Draw(image)
    zoom = cam[2]
    horizon = _project(540, 900, cam, drift, 1)[1]
    draw.rectangle((0, max(0, horizon), W, H), fill=(14, 40, 62))
    for band in range(10):
        y = horizon + 50 + band * 70 + np.sin(drift * 0.8 + band) * 5
        if 0 <= y <= H:
            draw.line((0, y, W, y), fill=(22 + band, 64, 86), width=2)
    sun_world = 280 if progress < 0.38 or progress > 0.7 else 1100
    sun = _project(780, sun_world, cam, drift, 1)
    sun_r = 64 * zoom
    if progress < 0.38 or progress > 0.7:
        draw.ellipse((sun[0] - sun_r, sun[1] - sun_r, sun[0] + sun_r, sun[1] + sun_r), fill=(255, 186, 70))
        glow_y = horizon + 70 * zoom
        draw.ellipse((sun[0] - 16 * zoom, glow_y, sun[0] + 16 * zoom, glow_y + 46 * zoom), fill=(255, 170, 70))
    # Same red sari, same spot. Quadrilateral order stays left-shoulder, right-shoulder, right-foot, left-foot.
    ls, rs = _project(470, 1120, cam, drift, 0), _project(610, 1120, cam, drift, 0)
    lf, rf = _project(500, 1500, cam, drift, 0), _project(590, 1500, cam, drift, 0)
    draw.polygon([ls, rs, rf, lf], fill=(166, 36, 32))
    head = _project(540, 1040, cam, drift, 0)
    hr = 32 * zoom
    draw.ellipse((head[0] - hr, head[1] - hr, head[0] + hr, head[1] + hr * 0.9), fill=(196, 144, 102))
    basket_u = min(1.0, max(0.0, (progress - 0.2) / 0.14))
    bx = 540 - (1 - basket_u) * 380
    basket = _project(bx, 1260, cam, drift, 8 * (1 - basket_u))
    bw, bh = 50 * zoom, 24 * zoom
    draw.polygon([(basket[0] - bw, basket[1]), (basket[0] + bw, basket[1]), (basket[0] + bw * 0.7, basket[1] + bh), (basket[0] - bw * 0.7, basket[1] + bh)], fill=(112, 68, 28))
    if progress > 0.4:
        flame = _project(600, 1180, cam, drift, 0)
        draw.ellipse((flame[0] - 7 * zoom, flame[1] - 16 * zoom, flame[0] + 7 * zoom, flame[1] + 6 * zoom), fill=(255, 210, 90))
    ripple = _project(545, 1520, cam, drift, 4)
    radius = (16 + (progress * 90) % 40) * zoom
    draw.ellipse((ripple[0] - radius, ripple[1] - radius * 0.28, ripple[0] + radius, ripple[1] + radius * 0.28), outline=(190, 220, 226), width=max(2, int(3 * zoom)))
    if caption:
        draw.text((70, H - 250), caption[:42], font=FONT, fill=(255, 244, 220))
    return image


def _voice(spans: list[tuple[str, float, float]], dest: Path) -> None:
    parts = []
    for path in sorted(RETAIN.glob("[0-9][0-9].wav")):
        with wave.open(str(path)) as handle:
            rate, width, channels = handle.getframerate(), handle.getsampwidth(), handle.getnchannels()
            parts.append(handle.readframes(handle.getnframes()))
    gap = b"\x00" * int(rate * 0.18) * width * channels
    audio = gap.join(parts)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(dest), "w") as handle:
        handle.setnchannels(channels)
        handle.setsampwidth(width)
        handle.setframerate(rate)
        handle.writeframes(audio)


def render() -> int:
    rules = guide()
    record("chhath_stills", {"fault": "separate_photos", "motion": "fake_zoom"})
    rules = guide()
    speeds = rules["parallax_px_per_sec"]
    assert rules["one_world"] and rules["whoosh_on_cut"] is False
    assert speeds[0] > speeds[1] > speeds[2]
    spans = _spans()
    total = spans[-1][1]
    frames = int(total * FPS)
    silent = JOB / "doc" / "world" / "silent.mp4"
    silent.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen([
        ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        str(silent),
    ], stdin=subprocess.PIPE)
    assert proc.stdin is not None
    for i in range(frames):
        now = i / FPS
        index = max(k for k, (_text, start, _end) in enumerate(spans) if start <= now)
        _text, start, end = spans[index]
        frac = (now - start) / max(end - start, 0.01)
        cam = _cam(index, frac)
        caption = _text if len(_text) < 43 else _text[:40] + "..."
        proc.stdin.write(_frame(now / total, cam, now, caption).convert("RGB").tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ghat encode failed")
    voice = JOB / "doc" / "world" / "voice.wav"
    _voice(spans, voice)
    final = JOB / "chhath_vertical_world.mp4"
    drone = ROOT / "jobs" / "raga-tunes" / "yaman_loop.wav"
    if drone.is_file():
        run([
            "-i", str(silent), "-i", str(voice), "-stream_loop", "-1", "-i", str(drone),
            "-filter_complex", "[1:a]aformat=sample_rates=48000:channel_layouts=stereo[v];[2:a]volume=0.12,aformat=sample_rates=48000:channel_layouts=stereo[m];[v][m]amix=inputs=2:duration=first:dropout_transition=0[a]",
            "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-shortest", str(final),
        ])
    else:
        run(["-i", str(silent), "-i", str(voice), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-shortest", str(final)])
    rules = record("chhath_world", {"continuity": "one_world", "chain": rules["chain"], "seconds": round(total, 1), "parallax_px_per_sec": speeds})
    meta = {"file": str(final), "seconds": round(total, 1), "rules": rules}
    (JOB / "world.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(json.dumps({"file": str(final), "seconds": round(total, 1)}))
    return 0
