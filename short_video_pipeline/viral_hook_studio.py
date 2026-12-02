"""
viral_hook_studio.py — 0-5 Second Multi-Image Collage & Split-Screen Hook Engine
===============================================================================
Breakthrough first-5-second visual retention studio built for top viral
true-crime & documentary Shorts/Reels:

1. Multi-Photo Detective Pinboard Collage (`build_multi_photo_collage_board`):
   Combines 2-4 verified real reporting photos on frame 1 (main wreckage/scene +
   framed suspect portrait with crimson evidence pin + secondary macro clue +
   glowing SMS/Forensic alert pill + red thread connectors + on-screen sources).
2. Top/Bottom Live Split-Screen Hook (`render_split_screen_hook_unit`):
   Combines live moving atmospheric B-roll MP4 (top 50%, e.g. car fire / siren)
   with zoomed verified press photo (bottom 50%, e.g. accused/police press shot)
   separated by an animated neon crime divider + HUD overlay.
3. Weighted 0-5s Hook Scheduler (`allocate_hook_cut_durations`):
   Instead of dividing a 10-13s Beat 1 evenly (which leaves 4+s static frames),
   front-loads the first 4.8-5.0s with 3 rapid ~1.6s micro-cuts!
"""
from __future__ import annotations

from pathlib import Path
import subprocess
from typing import Any, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from short_video_pipeline.design_system import (
    TOKENS,
    ensure_safe_currency,
    load_font,
    sanitize_ascii_tag,
)
from short_video_pipeline.ffmpeg_contract import ffmpeg_contract


def allocate_hook_cut_durations(
    beat_duration_s: float,
    num_cuts: int,
    front_target_s: float = 1.65,
) -> List[float]:
    """
    Allocates cut durations within Beat 1 so the first 2-3 cuts fire inside the
    critical 0.0-5.0s scroll window (~1.5s-1.8s each) instead of stretching evenly.
    Any remaining seconds in Beat 1 are distributed smoothly across trailing cuts.
    """
    if num_cuts <= 1:
        return [round(beat_duration_s, 2)]

    durs: List[float] = []
    # Front-load up to first 3 cuts inside ~5.0s when beat is long enough
    front_n = min(3, num_cuts - 1) if beat_duration_s >= 6.5 and num_cuts >= 3 else 0
    if front_n > 0:
        for _ in range(front_n):
            durs.append(round(front_target_s, 2))
        rem = max(1.2 * (num_cuts - front_n), beat_duration_s - sum(durs))
        tail_n = num_cuts - front_n
        base_tail = round(rem / tail_n, 2)
        for i in range(tail_n):
            durs.append(base_tail)
    else:
        base = round(beat_duration_s / num_cuts, 2)
        durs = [base] * num_cuts

    # Exact float reconciliation on final cut so audio stays frame-locked
    diff = round(beat_duration_s - sum(durs), 2)
    durs[-1] = round(max(1.1, durs[-1] + diff), 2)
    return durs


def _paste_framed_photo(
    canvas: Image.Image,
    photo_path: Path,
    box: Tuple[int, int, int, int],
    border_col: Tuple[int, int, int],
    stamp_text: str = "",
    stamp_col: Tuple[int, int, int] = (239, 68, 68),
    centering: Tuple[float, float] = (0.5, 0.35),
) -> None:
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    if not photo_path.exists():
        return

    with Image.open(photo_path) as im:
        rgb = ImageOps.exif_transpose(im).convert("RGB")
        # Contrast + crisp boost for thumbnail punch
        fitted = ImageOps.fit(rgb, (w, h), method=ImageResampling_SAFE(), centering=centering)

    # Subtle drop shadow onto canvas
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle([x0 + 8, y0 + 10, x1 + 8, y1 + 10], radius=16, fill=(4, 7, 13))

    # Rounded mask paste
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w, h], radius=14, fill=255)
    canvas.paste(fitted, (x0, y0), mask)

    draw.rounded_rectangle([x0, y0, x1, y1], radius=14, outline=border_col, width=5)

    if stamp_text:
        sc_f = max(20, int(round(22 * (w / 498.0 if w > 520 else (w / 360.0)))))
        f_st = load_font("C:/Windows/Fonts/consolab.ttf", min(44, sc_f))
        safe_st = ensure_safe_currency(sanitize_ascii_tag(stamp_text).upper(), f_st)
        tb = draw.textbbox((0, 0), safe_st, font=f_st)
        pad_x = max(12, int(round(w * 0.03)))
        sw = (tb[2] - tb[0]) + pad_x * 2
        box_h = (tb[3] - tb[1]) + max(14, int(round(h * 0.025)))
        sx0 = x0 + max(12, int(round(w * 0.03)))
        sy0 = y1 - box_h - max(10, int(round(h * 0.02)))
        draw.rounded_rectangle([sx0, sy0, sx0 + sw, sy0 + box_h], radius=12, fill=(11, 19, 30), outline=stamp_col, width=3)
        draw.text((sx0 + pad_x, sy0 + 6), safe_st, fill=stamp_col, font=f_st)


def ImageResampling_SAFE():
    return Image.Resampling.LANCZOS


def build_multi_photo_collage_board(
    out_path: str | Path,
    photos: Sequence[dict[str, Any]],
    alert_title: str = "DEAD MAN SENT TEXT",
    alert_sub: str = "02:14 AM • SECRET SIM ACTIVE",
    canvas_w: int = 1080,
    canvas_h: int = 1920,
) -> Path:
    """
    Creates a high-impact detective pinboard multi-photo collage for the first 0-1.7s hook.
    Combines 3 real reporting photos with crimson forensic thread lines, tape pins,
    and an alert notification pill strictly above the caption zone (y <= 1165).

    Each photo dict: {"path": Path|str, "label": str, "tone": "danger"|"amber"|"cyan", "centering": (x,y)}
    """
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGB", (canvas_w, canvas_h), TOKENS.bg_rgb)
    draw = ImageDraw.Draw(im)
    sx = canvas_w / 1080.0
    sy = canvas_h / 1920.0
    sc = lambda v: int(round(v * sx))
    scy = lambda v: int(round(v * sy))

    # Atmospheric radial crimson/navy glow + subtle evidence grid
    for gx in range(sc(60), canvas_w - sc(60), sc(90)):
        draw.line([(gx, scy(190)), (gx, scy(1180))], fill=(18, 29, 44), width=max(1, sc(1)))
    for gy in range(scy(190), scy(1190), scy(90)):
        draw.line([(sc(60), gy), (canvas_w - sc(60), gy)], fill=(18, 29, 44), width=max(1, sc(1)))

    glow = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([sc(120), scy(260), sc(960), scy(1080)], fill=(239, 68, 68, 38))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=max(10, sc(42))))
    im = Image.alpha_composite(im.convert("RGBA"), glow).convert("RGB")
    draw = ImageDraw.Draw(im)

    # Resolve up to 3 photos cleanly (left primary crime scene + top-right suspect + bottom-right evidence)
    p0 = photos[0] if len(photos) > 0 else {}
    p1 = photos[1] if len(photos) > 1 else p0
    p2 = photos[2] if len(photos) > 2 else p1

    # Coordinates stay cleanly inside safe X=[70..955] & Y=[275..1160] (scaled cleanly to 1080p or 4K)
    box_main = (sc(72), scy(295), sc(570), scy(920))
    box_top_r = (sc(595), scy(295), sc(955), scy(675))
    box_bot_r = (sc(595), scy(700), sc(955), scy(1045))

    _paste_framed_photo(
        im, Path(str(p0.get("path", ""))), box_main,
        border_col=(245, 158, 11),
        stamp_text=str(p0.get("label", "SCENE EVIDENCE")),
        stamp_col=(245, 158, 11),
        centering=tuple(p0.get("centering", (0.5, 0.45))),
    )
    _paste_framed_photo(
        im, Path(str(p1.get("path", ""))), box_top_r,
        border_col=(239, 68, 68),
        stamp_text=str(p1.get("label", "ACCUSED • ALIVE?")),
        stamp_col=(239, 68, 68),
        centering=tuple(p1.get("centering", (0.5, 0.25))),
    )
    _paste_framed_photo(
        im, Path(str(p2.get("path", ""))), box_bot_r,
        border_col=(56, 189, 248),
        stamp_text=str(p2.get("label", "POLICE PROBE")),
        stamp_col=(56, 189, 248),
        centering=tuple(p2.get("centering", (0.5, 0.40))),
    )

    # Red Detective Pinboard Connector Thread linking all 3 photos!
    draw = ImageDraw.Draw(im)
    pin_pts = [(sc(480), scy(420)), (sc(630), scy(460)), (sc(660), scy(760))]
    draw.line(pin_pts, fill=(239, 68, 68), width=max(4, sc(6)))
    for px, py in pin_pts:
        r_pin = sc(10)
        draw.ellipse([px - r_pin, py - r_pin, px + r_pin, py + r_pin], fill=(239, 68, 68), outline=(255, 255, 255), width=max(2, sc(2)))

    # Floating glowing Alert / SMS Intercept Pill at bottom of pinboard (y=945..1160 across left+gap)
    f_al = load_font("C:/Windows/Fonts/segoeuib.ttf", sc(30))
    f_sub = load_font("C:/Windows/Fonts/consolab.ttf", sc(22))
    safe_t = ensure_safe_currency(sanitize_ascii_tag(alert_title).upper(), f_al)
    safe_s = ensure_safe_currency(sanitize_ascii_tag(alert_sub).upper(), f_sub)
    draw.rounded_rectangle([sc(72), scy(1068), sc(955), scy(1176)], radius=sc(16), fill=(24, 12, 18), outline=(239, 68, 68), width=max(2, sc(3)))
    draw.ellipse([sc(96), scy(1094), sc(116), scy(1114)], fill=(239, 68, 68))
    draw.text((sc(132), scy(1084)), safe_t, fill=(255, 255, 255), font=f_al)
    draw.text((sc(132), scy(1130)), safe_s, fill=(56, 189, 248), font=f_sub)

    im.save(out, quality=94)
    return out


def render_split_screen_hook_unit(
    clip_path: Path,
    photo_path: Path,
    overlay_png: Path,
    out_mp4: Path,
    duration_s: float = 1.65,
    seek_s: float = 0.8,
    fps: int = 30,
    width: int = 1080,
    height: int = 1920,
) -> Path:
    """
    Renders a fast-cut 9:16 Split-Screen Hook Clip:
    - Top Half (1080x880): Live-motion atmospheric video B-roll (car fire / police siren)
    - Bottom Half (1080x1040): Real verified reporting photo with subtle punch-zoom
    - Animated neon red divider + unified HUD overlay composited cleanly via FFmpeg.
    """
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    top_h = 840
    bot_h = height - top_h
    frames = max(20, int(round(duration_s * fps)))
    f_den = max(1, frames - 1)

    # Zoom-in bottom real photo gently (1.0 -> 1.09) for tactile motion while top B-roll plays
    fc = (
        f"[0:v]scale={width}:{top_h}:force_original_aspect_ratio=increase,"
        f"crop={width}:{top_h},eq=contrast=1.15:brightness=-0.05:saturation=1.22,fps={fps}[top];"
        f"[1:v]scale={width * 2}:{bot_h * 2}:flags=lanczos,"
        f"zoompan=z='1.00+0.09*(on/{f_den})':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)*0.25':"
        f"d={frames}:s={width}x{bot_h}:fps={fps},eq=contrast=1.12:brightness=-0.08[bot];"
        f"[top][bot]vstack=inputs=2,"
        f"drawbox=x=0:y={top_h-4}:w={width}:h=8:color=0xEF4444:t=fill[stacked];"
        f"[2:v]scale={width}:{height},format=rgba[ov];"
        f"[stacked][ov]overlay=0:0:shortest=1,format=yuv420p[vout]"
    )
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-stream_loop", "-1", "-ss", f"{seek_s:.2f}", "-i", str(clip_path),
        "-loop", "1", "-i", str(photo_path),
        "-loop", "1", "-i", str(overlay_png),
        "-filter_complex", fc,
        "-map", "[vout]",
        "-t", f"{duration_s:.3f}",
        *ffmpeg_contract.build_vcodec_args(8500),
        "-an", "-movflags", "+faststart", str(out_mp4),
    ]
    subprocess.run(cmd, check=True)
    return out_mp4
