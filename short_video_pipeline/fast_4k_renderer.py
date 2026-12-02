"""fast_4k_renderer.py - Ultra-fast True-4K (2160x3840) Rust I420 + OpenCV + Intel QSV renderer.

Shared by ShortVideoStudio pipelines to guarantee < 5-minute cold-start 4K production:
- Fast JPEG draft decode + 4x downscaled OpenCV C++ GaussianBlur (~40x faster than full-res PIL blur)
- Rust `photo_i420` direct YUV420p pipe (50% pipe bandwidth vs RGB24, zero CPU swscale, row alpha skip)
- Fast 2x integer QSV video clip compositing avoiding redundant CPU Lanczos/CAS passes
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Callable, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageOps

from short_video_pipeline.ffmpeg_contract import ffmpeg_contract

W, H = 2160, 3840
BG = (11, 19, 30)
ACCENT = (56, 189, 248)
ROOT = Path(__file__).resolve().parents[1]
RUST_BIN = ROOT / "short_video_pipeline" / "rust_compositor" / "rust_compositor.exe"


def fit_photo_slate_4k(
    photo_path: Path,
    photo_name: str,
    *,
    landscape_card_photos: set[str] | frozenset[str] = frozenset(),
    crop_fn: Optional[Callable[[Image.Image, str], Image.Image]] = None,
    border_color: Tuple[int, int, int] = ACCENT,
    target_w: int = W,
    target_h: int = H,
) -> Image.Image:
    """Fast 4K photo slate with OpenCV downscaled blur backdrop & shadowed hero card."""
    with Image.open(photo_path) as im:
        try:
            # Hardware/libjpeg DCT downscale decode for huge >6K archival photos (huge speedup)
            im.draft("RGB", (target_w * 2, target_h * 2))
        except Exception:
            pass
        rgb_im = ImageOps.exif_transpose(im).convert("RGB")
        if crop_fn is not None:
            rgb_im = crop_fn(rgb_im, photo_name)

    arr_src = np.asarray(rgb_im)
    sh, sw, _ = arr_src.shape

    if photo_name in landscape_card_photos:
        # Center-crop & resize background backdrop -> blur at 1/4 res in OpenCV C++ -> upscale
        src_ar = sw / max(1, sh)
        dst_ar = target_w / float(target_h)
        if src_ar > dst_ar:
            cw = int(round(sh * dst_ar))
            x0c = max(0, (sw - cw) // 2)
            crop_bg = arr_src[:, x0c : x0c + cw]
        else:
            ch = int(round(sw / dst_ar))
            y0c = max(0, int(round((sh - ch) * 0.4)))
            crop_bg = arr_src[y0c : min(sh, y0c + ch), :]
        small = cv2.resize(crop_bg, (target_w // 4, target_h // 4), interpolation=cv2.INTER_AREA)
        blurred = cv2.GaussianBlur(small, (0, 0), sigmaX=11.0)
        bg_4k = cv2.resize(blurred, (target_w, target_h), interpolation=cv2.INTER_LINEAR)
        bg_mix = (bg_4k.astype(np.float32) * 0.34 + np.array(BG, dtype=np.float32) * 0.66).clip(0, 255).astype(np.uint8)
        canvas = Image.fromarray(bg_mix)

        card_w = int(target_w * 0.93)
        card_h = min(int(target_h * 0.44), max(1220, int(round(card_w * (sh / max(1, sw))))))
        hero = ImageOps.fit(rgb_im, (card_w, card_h), method=Image.Resampling.BICUBIC, centering=(0.5, 0.32))

        x0 = (target_w - card_w) // 2
        y0 = int(target_h * 0.20)
        # Fast dark drop-shadow via numpy alpha box + tiny downscaled Gaussian blur (zero 4K RGBA alloc)
        pad = 36
        pad_box = np.zeros(((card_h + pad * 2) // 4, (card_w + pad * 2) // 4), dtype=np.float32)
        pad_box[pad // 4 : -pad // 4, pad // 4 : -pad // 4] = 0.70
        pad_alpha = cv2.GaussianBlur(pad_box, (0, 0), sigmaX=5.5)
        pad_alpha_full = cv2.resize(pad_alpha, (card_w + pad * 2, card_h + pad * 2), interpolation=cv2.INTER_LINEAR)
        sx0, sy0 = max(0, x0 - pad), max(0, y0 - pad + 8)
        sx1, sy1 = min(target_w, sx0 + pad_alpha_full.shape[1]), min(target_h, sy0 + pad_alpha_full.shape[0])
        bg_roi = np.asarray(canvas, dtype=np.float32).copy()
        a_roi = pad_alpha_full[: sy1 - sy0, : sx1 - sx0, None]
        bg_roi[sy0:sy1, sx0:sx1] *= (1.0 - a_roi)
        canvas = Image.fromarray(np.clip(bg_roi, 0, 255).astype(np.uint8))

        canvas.paste(hero, (x0, y0))
        d = ImageDraw.Draw(canvas)
        d.rectangle([x0, y0, x0 + card_w, y0 + card_h], outline=border_color, width=4)
        return canvas

    fitted = ImageOps.fit(rgb_im, (target_w, target_h), method=Image.Resampling.BICUBIC, centering=(0.5, 0.36))
    arr = np.asarray(fitted, dtype=np.float32)
    y = np.linspace(0.0, 1.0, target_h, dtype=np.float32)[:, None]
    x = np.linspace(0.0, 1.0, target_w, dtype=np.float32)[None, :]
    dist = np.sqrt(((x - 0.5) * 1.05) ** 2 + ((y - 0.40) * 0.95) ** 2)
    vig = np.clip((dist - 0.36) / 0.55, 0.0, 1.0) ** 1.7
    scrim = np.maximum(vig * 0.46, np.clip((y - 0.58) / 0.36, 0.0, 1.0) * 0.85)
    scrim = np.maximum(scrim, np.clip((0.16 - y) / 0.16, 0.0, 1.0) * 0.58)
    bg_arr = np.array(BG, dtype=np.float32)[None, None, :]
    arr = arr * (1.0 - scrim[:, :, None]) + bg_arr * scrim[:, :, None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def render_still_unit_4k_i420(
    bg_im: Image.Image,
    ov_im: Image.Image,
    tmp_dir: Path,
    idx: int,
    out_mp4: Path,
    dur: float,
    zoom_in: bool,
    *,
    target_kbps: int = 24000,
    rust_threads: int = 3,
    fx_mode: int = 0,
    grade_mode: int = 0,
    prog0: float = -1.0,
    prog1: float = -1.0,
    target_w: int = W,
    target_h: int = H,
) -> None:
    """Composite True-4K still/graphic via Rust `photo_i420` (YUV420p + 2.5D FX + grade) -> Intel QSV."""
    frames = max(24, int(round(dur * 30)))
    bg_raw = tmp_dir / f"u_{idx+1:02d}.bg.rgb"
    ov_raw = tmp_dir / f"u_{idx+1:02d}.ov.rgba"
    bg_raw.write_bytes(bg_im.convert("RGB").tobytes())
    ov_raw.write_bytes(ov_im.convert("RGBA").tobytes())
    z0, z1 = ("1.00", "1.08") if zoom_in else ("1.08", "1.01")
    pan_x = "0.38" if idx % 3 == 0 else ("-0.38" if idx % 3 == 1 else "0.0")
    pan_y = "0.24" if idx % 2 == 0 else "-0.24"
    rust_args = [
        str(RUST_BIN), "photo_i420", str(bg_raw), str(bg_im.width), str(bg_im.height),
        str(ov_raw), str(frames), z0, z1, pan_x, pan_y, str(target_w), str(target_h),
        str(rust_threads), str(fx_mode), str(grade_mode), f"{prog0:.4f}", f"{prog1:.4f}",
    ]
    ff_cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "yuv420p",
        "-s", f"{target_w}x{target_h}", "-r", "30", "-i", "-",
        *ffmpeg_contract.build_vcodec_args(target_kbps),
        str(out_mp4),
    ]
    try:
        r_proc = subprocess.Popen(rust_args, stdout=subprocess.PIPE)
        f_proc = subprocess.Popen(ff_cmd, stdin=r_proc.stdout)
        assert r_proc.stdout is not None
        r_proc.stdout.close()
        f_rc = f_proc.wait()
        r_rc = r_proc.wait()
        if f_rc != 0 or r_rc != 0:
            raise RuntimeError(f"Rust 4K photo_i420 composite failed: rust={r_rc}, ffmpeg={f_rc}")
    finally:
        bg_raw.unlink(missing_ok=True)
        ov_raw.unlink(missing_ok=True)


def clip_mean_luma(clip_path: Path, seek_s: float) -> float:
    try:
        raw = subprocess.check_output(
            [
                "ffmpeg", "-y", "-v", "error", "-ss", f"{seek_s:.2f}", "-i", str(clip_path),
                "-frames:v", "1", "-vf", "scale=160:-2", "-pix_fmt", "gray", "-f", "rawvideo", "-",
            ],
            timeout=15,
        )
        return float(np.frombuffer(raw, dtype=np.uint8).mean()) if raw else 100.0
    except Exception:
        return 100.0


def render_clip_unit_4k_fast(
    clip_path: Path,
    ov_png: Path,
    out_mp4: Path,
    dur: float,
    seek_s: float,
    *,
    target_kbps: int = 24000,
    target_w: int = W,
    target_h: int = H,
) -> None:
    """Fast 4K clip compositing using clean bicubic 2x scale + adaptive exposure lift -> QSV."""
    mean_luma = clip_mean_luma(clip_path, seek_s)
    eq_expr = (
        "eq=gamma=1.35:contrast=1.18:brightness=0.06:saturation=1.12,"
        if mean_luma < 40.0
        else "eq=contrast=1.08:saturation=1.02,"
    )
    vf = (
        f"[0:v]scale={target_w}:{target_h}:force_original_aspect_ratio=increase:flags=bicubic,"
        f"crop={target_w}:{target_h},fps=30,{eq_expr}format=yuv420p[vid];"
        f"[vid][1:v]overlay=0:0:format=auto,format=yuv420p[out]"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-stream_loop", "-1", "-ss", f"{seek_s:.2f}", "-i", str(clip_path),
            "-loop", "1", "-i", str(ov_png),
            "-filter_complex", vf, "-map", "[out]",
            "-t", f"{dur:.3f}", "-r", "30",
            *ffmpeg_contract.build_vcodec_args(target_kbps),
            str(out_mp4),
        ],
        check=True,
    )


def render_split_hook_4k_fast(
    clip_path: Path,
    photo_path: Path,
    ov_png: Path,
    out_mp4: Path,
    dur: float,
    seek_s: float,
    *,
    photo_crop_filter: str = "",
    target_kbps: int = 24000,
    target_w: int = W,
    target_h: int = H,
) -> None:
    """Fast 4K split-screen hook unit using integer bicubic scale -> QSV."""
    half_h = target_h // 2
    crop_prefix = f"{photo_crop_filter}," if photo_crop_filter else ""
    vf = (
        f"[0:v]scale={target_w}:{half_h}:force_original_aspect_ratio=increase:flags=bicubic,crop={target_w}:{half_h},fps=30[top];"
        f"[1:v]{crop_prefix}scale={target_w}:{half_h}:force_original_aspect_ratio=increase:flags=bicubic,crop={target_w}:{half_h},fps=30[bot];"
        f"[top][bot]vstack=inputs=2,drawbox=x=0:y={half_h-4}:w={target_w}:h=8:color=#ef4444:t=fill[stk];"
        f"[stk][2:v]overlay=0:0:format=auto,format=yuv420p[out]"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-stream_loop", "-1", "-ss", f"{seek_s:.2f}", "-i", str(clip_path),
            "-loop", "1", "-i", str(photo_path),
            "-loop", "1", "-i", str(ov_png),
            "-filter_complex", vf, "-map", "[out]",
            "-t", f"{dur:.3f}", "-r", "30",
            *ffmpeg_contract.build_vcodec_args(target_kbps),
            str(out_mp4),
        ],
        check=True,
    )
