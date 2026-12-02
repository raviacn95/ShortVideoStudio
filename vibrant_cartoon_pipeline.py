from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import glob
import json
import os
from pathlib import Path
import re
import subprocess
import time
from PIL import Image, ImageDraw, ImageOps
from playwright.sync_api import sync_playwright

STYLE_BIBLE = (
    "Vibrant, ultra-detailed modern 2D editorial cartoon illustration, "
    "Studio Ghibli meets Kurzgesagt art style, rich warm gouache coloring, "
    "crisp hand-inked outlines, expressive characters, lush foliage, "
    "cinematic golden-hour and atmospheric lighting, deep layered background depth, "
    "9:16 vertical composition, clean darker uncluttered space in the bottom 25% for subtitles, "
    "no text, no letters, no watermarks, no speech bubbles."
)

BADGES = {
    "hook": "BENGALURU • THE GENESIS",
    "roots": "1909 • SCIENTIFIC ROOTS",
    "struggle": "TRAFFIC & INFRASTRUCTURE",
    "it_boom": "1985 • ELECTRONIC CITY",
    "startups": "2010 • THE STARTUP WAVE",
    "unicorns": "INDIA'S UNICORN CAPITAL",
    "global_hub": "UPI & GLOBAL TECH HUB",
    "outro": "WHERE THE FUTURE IS CODED",
}

# The 8 beats with dual sub-shots, exact text, and keyword highlights
BEATS_CONFIG = [
    {
        "id": "hook",
        "index": 0,
        "badge": "BENGALURU • THE GENESIS",
        "audio_stem": "00_hook_pro.wav",
        "shots": [
            {
                "id": "bengaluru_00_hook_a",
                "ratio": 0.50,
                "pan": "pan_right",
                "text": "एक वक्त था जब बेंगलुरु को सिर्फ गार्डन सिटी कहा जाता था...",
                "highlights": ["गार्डन सिटी"],
            },
            {
                "id": "bengaluru_00_hook_b",
                "ratio": 0.50,
                "pan": "pan_up",
                "text": "...फिर यह भारत का टेक कैपिटल कैसे बन गया?",
                "highlights": ["टेक कैपिटल"],
            },
        ],
    },
    {
        "id": "roots",
        "index": 1,
        "badge": "1909 • SCIENTIFIC ROOTS",
        "audio_stem": "01_roots_pro.wav",
        "shots": [
            {
                "id": "bengaluru_01_roots_a",
                "ratio": 0.50,
                "pan": "pan_left",
                "text": "1909 में IISc ने रखी विज्ञान और शोध की मजबूत नींव...",
                "highlights": ["1909", "IISc"],
            },
            {
                "id": "bengaluru_01_roots_b",
                "ratio": 0.50,
                "pan": "pan_right",
                "text": "...और बाद में ISRO व HAL ने दिए देश के सबसे कुशल वैज्ञानिक व इंजीनियर।",
                "highlights": ["ISRO", "HAL", "वैज्ञानिक"],
            },
        ],
    },
    {
        "id": "struggle",
        "index": 2,
        "badge": "TRAFFIC & INFRASTRUCTURE",
        "audio_stem": "02_struggle_pro.wav",
        "shots": [
            {
                "id": "bengaluru_02_struggle_a",
                "ratio": 0.50,
                "pan": "pan_right",
                "text": "भयानक ट्रैफिक जाम और हर चौराहे पर गाड़ियों की लंबी कतारें...",
                "highlights": ["ट्रैफिक जाम"],
            },
            {
                "id": "bengaluru_02_struggle_b",
                "ratio": 0.50,
                "pan": "pan_up",
                "text": "...ग्लोबल कॉम्पिटिशन हर साल शहर के इन्फ्रास्ट्रक्चर की परीक्षा लेते हैं।",
                "highlights": ["इन्फ्रास्ट्रक्चर"],
            },
        ],
    },
    {
        "id": "it_boom",
        "index": 3,
        "badge": "1985 • ELECTRONIC CITY",
        "audio_stem": "03_it_boom_pro.wav",
        "shots": [
            {
                "id": "bengaluru_03_it_boom_a",
                "ratio": 0.50,
                "pan": "pan_left",
                "text": "इसके बावजूद 1985 में टेक्सास इंस्ट्रूमेंट्स ने कदम रखा...",
                "highlights": ["1985"],
            },
            {
                "id": "bengaluru_03_it_boom_b",
                "ratio": 0.50,
                "pan": "pan_right",
                "text": "...और इंफोसिस ने इलेक्ट्रॉनिक सिटी में सॉफ्टवेयर क्रांति की नींव रखी।",
                "highlights": ["इंफोसिस", "सॉफ्टवेयर क्रांति"],
            },
        ],
    },
    {
        "id": "startups",
        "index": 4,
        "badge": "2010 • THE STARTUP WAVE",
        "audio_stem": "04_startups_pro.wav",
        "shots": [
            {
                "id": "bengaluru_04_startups_a",
                "ratio": 0.50,
                "pan": "pan_right",
                "text": "2010 के बाद कोरमंगला के कैफे और कमरों में कोड लिखा गया...",
                "highlights": ["2010", "कैफे"],
            },
            {
                "id": "bengaluru_04_startups_b",
                "ratio": 0.50,
                "pan": "pan_up",
                "text": "...फ्लिपकार्ट, स्विगी और ज़ोमैटो जैसी कंपनियों ने बड़े यूनिकॉर्न खड़े किए।",
                "highlights": ["फ्लिपकार्ट", "स्विगी", "यूनिकॉर्न"],
            },
        ],
    },
    {
        "id": "unicorns",
        "index": 5,
        "badge": "INDIA'S UNICORN CAPITAL",
        "audio_stem": "05_unicorns_pro.wav",
        "shots": [
            {
                "id": "bengaluru_05_unicorns_a",
                "ratio": 0.50,
                "pan": "pan_left",
                "text": "आज भारत के 100 से ज्यादा अरब डॉलर यूनिकॉर्न्स में से...",
                "highlights": ["100", "अरब डॉलर"],
            },
            {
                "id": "bengaluru_05_unicorns_b",
                "ratio": 0.50,
                "pan": "pan_right",
                "text": "...40 से अधिक इसी शहर की गलियों और स्टार्टअप हब से शुरू हुए हैं।",
                "highlights": ["40 से अधिक", "स्टार्टअप हब"],
            },
        ],
    },
    {
        "id": "global_hub",
        "index": 6,
        "badge": "UPI & GLOBAL TECH HUB",
        "audio_stem": "06_global_hub_pro.wav",
        "shots": [
            {
                "id": "bengaluru_06_global_hub_a",
                "ratio": 0.50,
                "pan": "pan_right",
                "text": "UPI और डिजिटल इन्फ्रास्ट्रक्चर ने चाय की दुकान तक क्रांति ला दी...",
                "highlights": ["UPI", "डिजिटल"],
            },
            {
                "id": "bengaluru_06_global_hub_b",
                "ratio": 0.50,
                "pan": "pan_up",
                "text": "...आज बेंगलुरु सिलिकॉन वैली को सीधी टक्कर देने वाला ग्लोबल हब है।",
                "highlights": ["सिलिकॉन वैली", "ग्लोबल हब"],
            },
        ],
    },
    {
        "id": "outro",
        "index": 7,
        "badge": "WHERE THE FUTURE IS CODED",
        "audio_stem": "07_outro_pro.wav",
        "shots": [
            {
                "id": "bengaluru_07_outro_a",
                "ratio": 0.50,
                "pan": "pan_left",
                "text": "सड़कों पर ट्रैफिक भले ही रुका हो, लेकिन यहां हर सेकंड नया कोड लिखा जा रहा है...",
                "highlights": ["नया कोड"],
            },
            {
                "id": "bengaluru_07_outro_b",
                "ratio": 0.50,
                "pan": "pan_right",
                "text": "...क्या कोई शहर बेंगलुरु से यह ताज छीन पाएगा?",
                "highlights": ["ताज"],
            },
        ],
    },
]


def _probe_duration(path: Path) -> float:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return max(0.5, float(res.stdout.strip()))


def find_image_for_shot(shot_id: str, search_dirs: list[Path]) -> Path:
    """Finds generated cartoon illustration by prefix matching."""
    for sdir in search_dirs:
        matches = list(sdir.glob(f"*{shot_id}*"))
        if matches:
            # Sort by modification time or size to take newest valid image
            valid = [m for m in matches if m.suffix.lower() in [".jpg", ".jpeg", ".png"]]
            if valid:
                return sorted(valid, key=lambda p: p.stat().st_mtime, reverse=True)[0]
    # Fallback to any recent cartoon image in search dirs
    for sdir in search_dirs:
        all_imgs = list(sdir.glob("*.jpg")) + list(sdir.glob("*.png"))
        if all_imgs:
            return all_imgs[0]
    raise FileNotFoundError(f"Could not find cartoon image for {shot_id}")


def apply_bottom_scrim_and_overscan(
    src_path: Path,
    out_path: Path,
    target_w: int = 1166,
    target_h: int = 2074,
) -> Path:
    """Pre-scales cartoon image to 1.08x (1166x2074) and applies a soft bottom gradient scrim."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src_path) as im:
        im = ImageOps.fit(im.convert("RGBA"), (target_w, target_h), method=Image.Resampling.LANCZOS)

        # Create gradient scrim overlay in bottom 28%
        scrim = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(scrim)
        grad_start_y = int(target_h * 0.70)
        grad_height = target_h - grad_start_y

        for y in range(grad_start_y, target_h):
            prog = (y - grad_start_y) / float(grad_height)
            # Smooth quadratic curve for natural cinematic vignette
            alpha = int(185 * (prog ** 1.35))
            draw.line([(0, y), (target_w, y)], fill=(12, 16, 22, alpha))

        # Composite scrim onto image
        combined = Image.alpha_composite(im, scrim)
        combined.convert("RGB").save(out_path, format="JPEG", quality=95)

    return out_path


def render_caption_card_png(
    badge: str,
    text: str,
    highlights: list[str],
    out_png: Path,
    browser_page,
) -> Path:
    """Renders a clean HarfBuzz Devanagari caption card with glowing badge and word highlights."""
    out_png.parent.mkdir(parents=True, exist_ok=True)

    # Highlight specified keywords in terracotta / golden pills
    formatted_text = text
    for kw in highlights:
        formatted_text = formatted_text.replace(
            kw,
            f'<span class="hl">{kw}</span>'
        )

    html = f"""<!DOCTYPE html>
<html lang="hi">
<head>
<meta charset="utf-8" />
<style>
  @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@700;800;900&family=Inter:wght@800;900&display=swap');

  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0; padding: 0;
    width: 980px; height: 380px;
    background: transparent;
    overflow: hidden;
    font-family: "Noto Sans Devanagari", "Nirmala UI", sans-serif;
  }}

  .card {{
    width: 980px; min-height: 340px;
    background: rgba(18, 22, 28, 0.78);
    backdrop-filter: blur(14px);
    border: 2px solid rgba(255, 255, 255, 0.16);
    border-radius: 36px;
    padding: 32px 42px;
    display: flex; flex-direction: column;
    justify-content: center; align-items: center;
    text-align: center;
    box-shadow: 0 16px 40px rgba(0, 0, 0, 0.5);
  }}

  .badge {{
    font-family: "Inter", sans-serif;
    font-size: 24px; font-weight: 900;
    letter-spacing: 0.10em;
    color: #FFAE58;
    text-transform: uppercase;
    background: rgba(255, 174, 88, 0.16);
    border: 1.5px solid rgba(255, 174, 88, 0.45);
    padding: 6px 24px; border-radius: 999px;
    margin-bottom: 20px;
  }}

  .caption {{
    font-size: 44px; font-weight: 800; line-height: 1.42;
    color: #FFFFFF;
    text-shadow: 0 4px 12px rgba(0, 0, 0, 0.7);
  }}

  .hl {{
    color: #16181B;
    background: #FFB35C;
    padding: 2px 14px;
    border-radius: 12px;
    font-weight: 900;
    display: inline-block;
    box-shadow: 0 4px 12px rgba(255, 179, 92, 0.4);
    margin: 0 4px;
  }}
</style>
</head>
<body>
  <div class="card">
    <div class="badge">{badge}</div>
    <div class="caption">{formatted_text}</div>
  </div>
</body>
</html>"""

    browser_page.set_content(html, wait_until="networkidle")
    card_el = browser_page.locator(".card")
    card_el.screenshot(path=str(out_png), omit_background=True)
    return out_png


def render_subshot_clip(
    shot_id: str,
    scrim_image: Path,
    caption_png: Path,
    dur_s: float,
    pan_type: str,
    out_mp4: Path,
) -> Path:
    """Renders a hardware-accelerated 1080x1920 sub-shot with camera motion and caption overlay."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    # Detect hardware encoder
    chk = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True)
    if "h264_qsv" in chk.stdout:
        enc_args = ["-c:v", "h264_qsv", "-global_quality", "20"]
    else:
        enc_args = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "19"]

    # Camera motion expressions (from 1166x2074 overscan down to 1080x1920)
    dur_str = f"{dur_s:.3f}"
    if pan_type == "pan_right":
        crop_expr = f"crop=1080:1920:x='(in_w-out_w)*(t/{dur_str})':y='(in_h-out_h)/2'"
    elif pan_type == "pan_left":
        crop_expr = f"crop=1080:1920:x='(in_w-out_w)*(1-t/{dur_str})':y='(in_h-out_h)/2'"
    elif pan_type == "pan_up":
        crop_expr = f"crop=1080:1920:x='(in_w-out_w)/2':y='(in_h-out_h)*(1-t/{dur_str})'"
    else:
        crop_expr = f"crop=1080:1920:x='(in_w-out_w)/2':y='(in_h-out_h)/2'"

    # FFmpeg filter: camera crop + vibrancy pop + caption card overlay
    filter_complex = (
        f"[0:v]{crop_expr},eq=contrast=1.06:saturation=1.14[v0];"
        f"[v0][1:v]overlay=x=(W-w)/2:y=H-h-120:format=auto[outv]"
    )

    cmd = [
        "ffmpeg", "-y",
        "-loop", "1", "-t", str(dur_s), "-i", str(scrim_image),
        "-loop", "1", "-t", str(dur_s), "-i", str(caption_png),
        "-filter_complex", filter_complex,
        "-map", "[outv]",
        *enc_args,
        "-r", "30", "-pix_fmt", "yuv420p", "-an",
        str(out_mp4)
    ]

    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return out_mp4


def generate_proof_sheet(mp4_path: Path, out_proof_jpg: Path) -> Path:
    dur = _probe_duration(mp4_path)
    ts = [round(dur * (i + 0.5) / 9.0, 2) for i in range(9)]
    frame_files = []
    tmp_dir = out_proof_jpg.parent / "proof_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    try:
        for idx, t in enumerate(ts):
            f_p = tmp_dir / f"f_{idx:02d}.jpg"
            subprocess.run(
                ["ffmpeg", "-y", "-ss", str(t), "-i", str(mp4_path), "-frames:v", "1", "-q:v", "3", str(f_p)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            frame_files.append(f_p)

        sheet = Image.new("RGB", (1080, 1920), (18, 22, 28))
        w_tile, h_tile = 340, 604
        for idx, f_p in enumerate(frame_files):
            r, c = divmod(idx, 3)
            with Image.open(f_p) as im:
                thumb = ImageOps.fit(im, (w_tile, h_tile), method=Image.Resampling.BILINEAR)
                sheet.paste(thumb, (15 + c * (w_tile + 10), 20 + r * (h_tile + 15)))
        sheet.save(out_proof_jpg, format="JPEG", quality=90)
    finally:
        for f in frame_files:
            f.unlink(missing_ok=True)
        if tmp_dir.exists():
            tmp_dir.rmdir()
    return out_proof_jpg


def run_vibrant_cartoon_pipeline(
    out_dir: Path,
    image_search_dirs: list[Path],
    master_audio_dir: Path,
) -> tuple[Path, Path]:
    t0 = time.monotonic()
    out_dir.mkdir(parents=True, exist_ok=True)
    scrim_dir = out_dir / "scrim_images"
    captions_dir = out_dir / "captions"
    clips_dir = out_dir / "clips"
    for d in [scrim_dir, captions_dir, clips_dir]:
        d.mkdir(parents=True, exist_ok=True)

    master_audio_wav = master_audio_dir / "final_master.wav"
    if not master_audio_wav.exists():
        raise FileNotFoundError(f"Missing master audio: {master_audio_wav}")

    print("\n" + "="*70)
    print(" VIBRANT STUDIO CARTOON PIPELINE (Ghibli x Kurzgesagt Aesthetic)")
    print(" 8 Beats | 16 Snappy Sub-Shots | Zero Real Photos | Fast QSV Motion")
    print("="*70)

    # 1. Preprocess all 16 cartoon images with scrim
    print("\n[Stage 1/4] Matching and preparing 16 cartoon panels with bottom scrim...")
    shot_images = {}
    for beat in BEATS_CONFIG:
        for s in beat["shots"]:
            raw_img = find_image_for_shot(s["id"], image_search_dirs)
            scrim_img = scrim_dir / f"{s['id']}_scrim.jpg"
            apply_bottom_scrim_and_overscan(raw_img, scrim_img)
            shot_images[s["id"]] = scrim_img
            print(f"  ✓ {s['id']}: {raw_img.name} -> {scrim_img.name}")

    # 2. Render all 16 caption cards using Playwright
    print("\n[Stage 2/4] Rendering 16 HarfBuzz Devanagari kinetic caption cards...")
    caption_pngs = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--disable-gpu"])
        page = browser.new_page(viewport={"width": 980, "height": 380}, device_scale_factor=1)

        for beat in BEATS_CONFIG:
            badge = beat["badge"]
            for s in beat["shots"]:
                cap_png = captions_dir / f"{s['id']}_cap.png"
                render_caption_card_png(badge, s["text"], s["highlights"], cap_png, page)
                caption_pngs[s["id"]] = cap_png
                print(f"  ✓ Caption: {s['id']} -> {cap_png.name}")

        browser.close()

    # 3. Render 16 sub-shot video clips with Intel QSV camera motion
    print("\n[Stage 3/4] Encoding 16 camera-motion clips with Intel QSV...")
    clip_tasks = []
    for beat in BEATS_CONFIG:
        b_audio = master_audio_dir / beat["audio_stem"]
        beat_dur = _probe_duration(b_audio)

        shots = beat["shots"]
        dur_a = round(beat_dur * shots[0]["ratio"], 3)
        dur_b = round(beat_dur - dur_a, 3)
        shot_durs = [dur_a, dur_b]

        for s, dur_s in zip(shots, shot_durs):
            out_clip = clips_dir / f"{s['id']}.mp4"
            clip_tasks.append((s["id"], shot_images[s["id"]], caption_pngs[s["id"]], dur_s, s["pan"], out_clip))

    # Run sub-shot rendering in parallel across 4 worker threads
    with ThreadPoolExecutor(max_workers=4) as pool:
        rendered_clips = list(pool.map(
            lambda t: render_subshot_clip(t[0], t[1], t[2], t[3], t[4], t[5]),
            clip_tasks
        ))

    # 4. Stream-copy stitch all 16 sub-shots and mux master audio
    print("\n[Stage 4/4] Stream-copy concatenating sub-shots and muxing mastered audio...")
    concat_txt = out_dir / "concat.txt"
    concat_txt.write_text("".join(f"file '{c.resolve().as_posix()}'\n" for c in rendered_clips), encoding="utf-8")

    master_mp4 = out_dir / "Bengaluru_Tech_Story_Hindi_VibrantCartoon_Master.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0", "-i", str(concat_txt),
            "-i", str(master_audio_wav),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
            str(master_mp4),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    proof_jpg = out_dir / "Bengaluru_Tech_Story_Hindi_VibrantCartoon_Proof.jpg"
    generate_proof_sheet(master_mp4, proof_jpg)

    elapsed = time.monotonic() - t0
    final_dur = _probe_duration(master_mp4)
    print("\n" + "="*70)
    print(f" [DONE] Master Vibrant Cartoon Rendered in {elapsed:.1f}s!")
    print(f"        Video: {master_mp4} ({final_dur:.2f}s)")
    print(f"        Proof: {proof_jpg}")
    print("="*70)

    return master_mp4, proof_jpg


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Render Studio Ghibli Vibrant Cartoon Short Video")
    parser.add_argument("--out-dir", type=str, default="out_vibrant_cartoon")
    args = parser.parse_args()

    # Search paths for generated cartoon images
    artifact_dir = Path(r"C:\Users\ravir\.gemini\antigravity\brain\ea808f76-223e-427a-98b1-6cfc596c8c94")
    workspace_dir = Path(r"c:\Users\ravir\OneDrive\Music\ShortVideoStudio")
    audio_dir = workspace_dir / "out_docu_pro/job_20261122_210941_502a6864779f/audio"

    run_vibrant_cartoon_pipeline(
        out_dir=Path(args.out_dir),
        image_search_dirs=[artifact_dir, workspace_dir],
        master_audio_dir=audio_dir,
    )
