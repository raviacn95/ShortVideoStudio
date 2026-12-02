"""
procedural_sketch_animator.py — Hand-Drawn Stroke-by-Stroke Sketch Clip Generator
=================================================================================
Generates CPU-friendly 1080x1920 progressive pencil/blueprint reveal clips
(inspired by Manim / rough.js) so every story has crisp animated sketches.
"""
from __future__ import annotations

import math
import subprocess
from pathlib import Path
from typing import List, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont


W, H = 1080, 1920
FONT_MONO = "C:/Windows/Fonts/consolab.ttf"


def _rough_line(draw: ImageDraw.ImageDraw, p1: Tuple[int, int], p2: Tuple[int, int], color: Tuple[int, int, int], width: int = 5, seed: int = 1) -> None:
    rng = np.random.default_rng(seed)
    steps = 12
    pts = []
    for i in range(steps + 1):
        t = i / steps
        jx = int(rng.integers(-3, 4)) if 0 < i < steps else 0
        jy = int(rng.integers(-3, 4)) if 0 < i < steps else 0
        pts.append((int(p1[0] + (p2[0] - p1[0]) * t + jx), int(p1[1] + (p2[1] - p1[1]) * t + jy)))
    draw.line(pts, fill=color, width=width)


def render_sketch_reveal_clip(
    title: str,
    strokes: List[Tuple[Tuple[int, int], Tuple[int, int]]],
    out_mp4: Path,
    dur_sec: float = 4.5,
    accent: Tuple[int, int, int] = (56, 189, 248),
) -> Path:
    """Renders a progressive stroke-by-stroke hand-drawn sketch animation directly to MP4 via stdin pipe + QSV."""
    from short_video_pipeline.ffmpeg_contract import ffmpeg_contract

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    fps = 30
    total_frames = max(30, int(round(dur_sec * fps)))
    n_strokes = max(1, len(strokes))

    try:
        font = ImageFont.truetype(FONT_MONO, 36)
    except Exception:
        font = ImageFont.load_default()

    # Pre-draw base background once
    base_im = Image.new("RGB", (W, H), (11, 19, 30))
    bd = ImageDraw.Draw(base_im)
    for gx in range(0, W, 90):
        bd.line([(gx, 0), (gx, H)], fill=(18, 28, 44), width=1)
    for gy in range(0, H, 90):
        bd.line([(0, gy), (W, gy)], fill=(18, 28, 44), width=1)
    bd.text((75, 180), title.upper(), fill=accent, font=font)

    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
        *ffmpeg_contract.build_vcodec_args(8500),
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None

    prev_vis = -1
    cur_im = base_im.copy()
    cur_bytes = cur_im.tobytes()
    for f_idx in range(total_frames):
        progress = min(1.0, (f_idx + 1) / (total_frames * 0.80))
        vis = int(math.ceil(progress * n_strokes))
        if vis != prev_vis:
            cur_im = base_im.copy()
            d = ImageDraw.Draw(cur_im)
            for idx, (p1, p2) in enumerate(strokes[:vis]):
                _rough_line(d, p1, p2, color=(235, 245, 255) if idx % 2 == 0 else accent, width=6, seed=idx + 10)
            cur_bytes = cur_im.tobytes()
            prev_vis = vis
        proc.stdin.write(cur_bytes)

    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"FFmpeg sketch pipe failed with exit code {rc}")
    return out_mp4
