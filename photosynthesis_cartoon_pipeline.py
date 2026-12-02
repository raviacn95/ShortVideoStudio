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

BADGES = {
    "photo_01_hook": "BIO-FACTORY • 2-STAGE POWER PLANT",
    "photo_02_equation": "CHEMICAL EQUATION • 6 CO₂ + 12 H₂O",
    "photo_03_light_rxn": "STAGE 1 • LIGHT REACTION",
    "photo_04_photolysis": "PHOTOLYSIS • O₂ + ATP + NADPH",
    "photo_05_calvin": "STAGE 2 • CALVIN CYCLE (STROMA)",
    "photo_06_rubisco": "CARBON FIXATION • RuBisCO + RuBP",
    "photo_07_checkpoint": "NEET CHECKPOINT • 6 TURNS",
    "photo_08_c4_kranz": "C4 ADVANTAGE • KRANZ ANATOMY",
    "photo_09_outro": "CLASS 12 / NEET • SAVE FOR REVISION",
}

BEATS_CONFIG = [
    {
        "id": "photo_01_hook",
        "index": 0,
        "badge": "BIO-FACTORY • 2-STAGE POWER PLANT",
        "audio_stem": "photo_01_hook.wav",
        "shots": [
            {
                "id": "photo_01_hook_a",
                "ratio": 0.50,
                "pan": "zoom_in",
                "text": "Stop thinking of photosynthesis as just plants making food...",
                "highlights": ["photosynthesis", "plants making food"],
            },
            {
                "id": "photo_01_hook_b",
                "ratio": 0.50,
                "pan": "pan_up",
                "text": "...inside every green leaf runs a microscopic two-stage power plant.",
                "highlights": ["microscopic", "two-stage power plant"],
            },
        ],
    },
    {
        "id": "photo_02_equation",
        "index": 1,
        "badge": "CHEMICAL EQUATION • 6 CO₂ + 12 H₂O",
        "audio_stem": "photo_02_equation.wav",
        "shots": [
            {
                "id": "photo_02_equation_a",
                "ratio": 0.50,
                "pan": "pan_right",
                "text": "Six molecules of carbon dioxide and twelve of water react in sunlight...",
                "highlights": ["6 CO₂", "12 H₂O", "sunlight"],
            },
            {
                "id": "photo_02_equation_b",
                "ratio": 0.50,
                "pan": "zoom_out",
                "text": "...to build one glucose molecule and release six oxygen.",
                "highlights": ["glucose", "C₆H₁₂O₆", "6 O₂"],
            },
        ],
    },
    {
        "id": "photo_03_light_rxn",
        "index": 2,
        "badge": "STAGE 1 • LIGHT REACTION",
        "audio_stem": "photo_03_light_rxn.wav",
        "shots": [
            {
                "id": "photo_03_light_rxn_a",
                "ratio": 0.50,
                "pan": "pan_left",
                "text": "Stage one is the Light Reaction inside thylakoid membranes...",
                "highlights": ["Stage 1", "Light Reaction", "thylakoid"],
            },
            {
                "id": "photo_03_light_rxn_b",
                "ratio": 0.50,
                "pan": "zoom_in",
                "text": "...Photosystem Two and Photosystem One launch electrons along the Z-scheme.",
                "highlights": ["PS II & PS I", "electrons", "Z-scheme"],
            },
        ],
    },
    {
        "id": "photo_04_photolysis",
        "index": 3,
        "badge": "PHOTOLYSIS • O₂ + ATP + NADPH",
        "audio_stem": "photo_04_photolysis.wav",
        "shots": [
            {
                "id": "photo_04_photolysis_a",
                "ratio": 0.50,
                "pan": "pan_up",
                "text": "Sunlight splits water by photolysis to replace lost electrons, releasing oxygen...",
                "highlights": ["photolysis", "water", "oxygen"],
            },
            {
                "id": "photo_04_photolysis_b",
                "ratio": 0.50,
                "pan": "pan_right",
                "text": "...while charging up cellular batteries: A-T-P and N-A-D-P-H.",
                "highlights": ["A-T-P", "N-A-D-P-H", "batteries"],
            },
        ],
    },
    {
        "id": "photo_05_calvin",
        "index": 4,
        "badge": "STAGE 2 • CALVIN CYCLE (STROMA)",
        "audio_stem": "photo_05_calvin.wav",
        "shots": [
            {
                "id": "photo_05_calvin_a",
                "ratio": 0.50,
                "pan": "pan_right",
                "text": "Stage two is the Calvin Cycle in the fluid stroma...",
                "highlights": ["Stage 2", "Calvin Cycle", "stroma"],
            },
            {
                "id": "photo_05_calvin_b",
                "ratio": 0.50,
                "pan": "zoom_in",
                "text": "...it needs no direct sunlight—just the A-T-P and N-A-D-P-H from stage one.",
                "highlights": ["no direct sunlight", "A-T-P & N-A-D-P-H"],
            },
        ],
    },
    {
        "id": "photo_06_rubisco",
        "index": 5,
        "badge": "CARBON FIXATION • RuBisCO + RuBP",
        "audio_stem": "photo_06_rubisco.wav",
        "shots": [
            {
                "id": "photo_06_rubisco_a",
                "ratio": 0.50,
                "pan": "pan_left",
                "text": "Here, enzyme RuBisCO fixes carbon dioxide with five-carbon R-u-B-P...",
                "highlights": ["RuBisCO", "CO₂", "RuBP (5C)"],
            },
            {
                "id": "photo_06_rubisco_b",
                "ratio": 0.50,
                "pan": "pan_up",
                "text": "...runs carboxylation, reduction, and regeneration, and builds glucose.",
                "highlights": ["Carboxylation", "Reduction", "Regeneration", "glucose"],
            },
        ],
    },
    {
        "id": "photo_07_checkpoint",
        "index": 6,
        "badge": "NEET CHECKPOINT • 6 TURNS",
        "audio_stem": "photo_07_checkpoint.wav",
        "shots": [
            {
                "id": "photo_07_checkpoint_a",
                "ratio": 0.50,
                "pan": "zoom_in",
                "text": "Exam checkpoint: making just one glucose takes six full turns of the Calvin Cycle...",
                "highlights": ["Exam checkpoint", "six full turns"],
            },
            {
                "id": "photo_07_checkpoint_b",
                "ratio": 0.50,
                "pan": "pan_right",
                "text": "...costing exactly eighteen A-T-P and twelve N-A-D-P-H.",
                "highlights": ["18 A-T-P", "12 N-A-D-P-H"],
            },
        ],
    },
    {
        "id": "photo_08_c4_kranz",
        "index": 7,
        "badge": "C4 ADVANTAGE • KRANZ ANATOMY",
        "audio_stem": "photo_08_c4_kranz.wav",
        "shots": [
            {
                "id": "photo_08_c4_kranz_a",
                "ratio": 0.50,
                "pan": "pan_left",
                "text": "In hot climates, C-3 plants waste energy on photorespiration...",
                "highlights": ["C-3 plants", "photorespiration"],
            },
            {
                "id": "photo_08_c4_kranz_b",
                "ratio": 0.50,
                "pan": "zoom_out",
                "text": "...C-4 plants like maize and sugarcane beat this using Kranz anatomy and PEP-case.",
                "highlights": ["C-4 plants", "Kranz anatomy", "PEP-case"],
            },
        ],
    },
    {
        "id": "photo_09_outro",
        "index": 8,
        "badge": "CLASS 12 / NEET • SAVE FOR REVISION",
        "audio_stem": "photo_09_outro.wav",
        "shots": [
            {
                "id": "photo_09_outro_a",
                "ratio": 0.50,
                "pan": "zoom_in",
                "text": "Save this for your exam revision...",
                "highlights": ["Save this", "exam revision"],
            },
            {
                "id": "photo_09_outro_b",
                "ratio": 0.50,
                "pan": "pan_up",
                "text": "...and comment the next Bio chapter you want in sixty seconds!",
                "highlights": ["next Bio chapter", "sixty seconds"],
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
    for sdir in search_dirs:
        matches = list(sdir.glob(f"*{shot_id}*"))
        if matches:
            valid = [m for m in matches if m.suffix.lower() in [".jpg", ".jpeg", ".png"]]
            if valid:
                return sorted(valid, key=lambda p: p.stat().st_mtime, reverse=True)[0]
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
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src_path) as im:
        im = ImageOps.fit(im.convert("RGBA"), (target_w, target_h), method=Image.Resampling.LANCZOS)
        scrim = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(scrim)
        grad_start_y = int(target_h * 0.70)
        grad_height = target_h - grad_start_y

        for y in range(grad_start_y, target_h):
            prog = (y - grad_start_y) / float(grad_height)
            alpha = int(195 * (prog ** 1.35))
            draw.line([(0, y), (target_w, y)], fill=(8, 18, 14, alpha))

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
    out_png.parent.mkdir(parents=True, exist_ok=True)
    formatted_text = text
    for kw in highlights:
        formatted_text = formatted_text.replace(
            kw,
            f'<span class="hl">{kw}</span>'
        )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@700;800;900&family=Instrument+Serif:ital@0;1&display=swap');

  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0; padding: 0;
    width: 980px; height: 380px;
    background: transparent;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    justify-content: flex-end;
    align-items: center;
    font-family: 'Inter', system-ui, sans-serif;
  }}
  .card {{
    width: 940px;
    background: rgba(10, 24, 18, 0.88);
    backdrop-filter: blur(28px);
    border: 2px solid rgba(80, 220, 140, 0.35);
    border-radius: 28px;
    padding: 24px 34px 28px 34px;
    box-shadow: 0 16px 48px rgba(0,0,0,0.55), inset 0 1px 0 rgba(255,255,255,0.15);
    display: flex;
    flex-direction: column;
    gap: 12px;
  }}
  .badge-row {{
    display: flex;
    align-items: center;
    gap: 10px;
  }}
  .badge {{
    display: inline-flex;
    align-items: center;
    gap: 8px;
    background: linear-gradient(135deg, #10B981, #059669);
    color: #FFFFFF;
    font-size: 19px;
    font-weight: 900;
    letter-spacing: 1.5px;
    text-transform: uppercase;
    padding: 6px 18px;
    border-radius: 999px;
    box-shadow: 0 4px 14px rgba(16, 185, 129, 0.45);
  }}
  .dot {{
    width: 8px; height: 8px;
    border-radius: 50%;
    background: #A7F3D0;
    box-shadow: 0 0 8px #A7F3D0;
  }}
  .caption-text {{
    color: #F3F4F6;
    font-size: 36px;
    font-weight: 800;
    line-height: 1.35;
    letter-spacing: -0.3px;
    margin: 0;
    text-shadow: 0 2px 8px rgba(0,0,0,0.7);
  }}
  .hl {{
    color: #6EE7B7;
    background: rgba(16, 185, 129, 0.22);
    border-bottom: 3px solid #10B981;
    padding: 2px 8px;
    border-radius: 6px;
    font-weight: 900;
  }}
</style>
</head>
<body>
  <div class="card">
    <div class="badge-row">
      <div class="badge"><span class="dot"></span>{badge}</div>
    </div>
    <p class="caption-text">{formatted_text}</p>
  </div>
</body>
</html>"""

    browser_page.set_content(html, wait_until="networkidle")
    browser_page.screenshot(path=str(out_png), omit_background=True)
    return out_png


def build_camera_motion_clip_qsv(
    scrim_image: Path,
    caption_png: Path,
    duration: float,
    pan_type: str,
    out_clip_mp4: Path,
) -> Path:
    out_clip_mp4.parent.mkdir(parents=True, exist_ok=True)
    frames = max(1, int(round(duration * 30.0)))

    # Pan/zoom math for 1166x2074 overscan -> 1080x1920 viewport
    if pan_type == "pan_right":
        x_expr = f"'min(86, {frames}*0 + (86*{frames}*0)/1 + t*(86/{duration}))'"
        y_expr = "'30'"
        crop_filter = f"crop=1080:1920:x={x_expr}:y={y_expr}"
    elif pan_type == "pan_left":
        x_expr = f"'max(0, 86 - t*(86/{duration}))'"
        y_expr = "'30'"
        crop_filter = f"crop=1080:1920:x={x_expr}:y={y_expr}"
    elif pan_type == "pan_up":
        x_expr = "'43'"
        y_expr = f"'min(70, t*(70/{duration}))'"
        crop_filter = f"crop=1080:1920:x={x_expr}:y={y_expr}"
    elif pan_type == "zoom_in":
        crop_filter = (
            f"scale=eval=frame:w='1166*(1+0.07*t/{duration})':h='2074*(1+0.07*t/{duration})',"
            f"crop=1080:1920:(in_w-1080)/2:(in_h-1920)/2"
        )
    elif pan_type == "zoom_out":
        crop_filter = (
            f"scale=eval=frame:w='1166*(1.07-0.07*t/{duration})':h='2074*(1.07-0.07*t/{duration})',"
            f"crop=1080:1920:(in_w-1080)/2:(in_h-1920)/2"
        )
    else:
        crop_filter = "crop=1080:1920:43:50"

    filter_complex = (
        f"[0:v]loop=loop={frames}:size=1:start=0,setpts=N/30/TB,"
        f"{crop_filter},format=yuv420p[base];"
        f"[base][1:v]overlay=x=(1080-980)/2:y=1920-380-45[vout]"
    )

    cmd = [
        "ffmpeg", "-y",
        "-i", str(scrim_image),
        "-i", str(caption_png),
        "-filter_complex", filter_complex,
        "-map", "[vout]",
        "-c:v", "h264_qsv",
        "-b:v", "5500k",
        "-preset", "veryfast",
        "-r", "30",
        "-t", f"{duration:.3f}",
        "-pix_fmt", "nv12",
        str(out_clip_mp4),
    ]

    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError:
        # Fallback to libx264
        cmd[cmd.index("h264_qsv")] = "libx264"
        cmd[cmd.index("nv12")] = "yuv420p"
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    return out_clip_mp4


def generate_proof_sheet(images: list[Path], out_proof_jpg: Path) -> Path:
    w, h = 360, 640
    cols = 6
    rows = (len(images) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w, rows * h), (10, 24, 18))
    for idx, img_path in enumerate(images):
        with Image.open(img_path) as im:
            thumb = ImageOps.fit(im.convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
            c = idx % cols
            r = idx // cols
            sheet.paste(thumb, (c * w, r * h))

    sheet.save(out_proof_jpg, format="JPEG", quality=90)
    return out_proof_jpg


def run_photosynthesis_pipeline(
    out_dir: Path,
    image_search_dirs: list[Path],
    master_audio_dir: Path,
) -> tuple[Path, Path]:
    t0 = time.monotonic()
    out_dir.mkdir(parents=True, exist_ok=True)
    scrim_dir = out_dir / "scrims"
    caption_dir = out_dir / "captions"
    clips_dir = out_dir / "clips"
    scrim_dir.mkdir(exist_ok=True)
    caption_dir.mkdir(exist_ok=True)
    clips_dir.mkdir(exist_ok=True)

    print("\n" + "="*70)
    print(" PHOTOSYNTHESIS CLASS 12 / NEET VIBRANT CARTOON PIPELINE")
    print(" 9 Beats | 18 Sub-Shots | Ghibli x Kurzgesagt Aesthetic | Intel QSV")
    print("="*70)

    # 1. Match and prepare 18 cartoon panels with scrim
    print("\n[Stage 1/4] Matching and preparing 18 cartoon panels with bottom scrim...")
    shot_items = []
    proof_images = []

    for beat in BEATS_CONFIG:
        b_id = beat["id"]
        audio_stem = master_audio_dir / beat["audio_stem"]
        beat_dur = _probe_duration(audio_stem)

        for shot in beat["shots"]:
            shot_id = shot["id"]
            img_path = find_image_for_shot(shot_id, image_search_dirs)
            proof_images.append(img_path)
            scrim_path = scrim_dir / f"{shot_id}_scrim.jpg"
            apply_bottom_scrim_and_overscan(img_path, scrim_path)

            shot_dur = beat_dur * shot["ratio"]
            shot_items.append({
                "beat_id": b_id,
                "badge": beat["badge"],
                "shot_id": shot_id,
                "pan": shot["pan"],
                "text": shot["text"],
                "highlights": shot["highlights"],
                "duration": shot_dur,
                "scrim_path": scrim_path,
            })
            print(f"  ✓ {shot_id}: {img_path.name} -> {scrim_path.name} ({shot_dur:.2f}s)")

    # 2. Render kinetic caption cards with Playwright
    print("\n[Stage 2/4] Rendering 18 HarfBuzz kinetic caption cards...")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 980, "height": 380})
        for item in shot_items:
            cap_png = caption_dir / f"{item['shot_id']}_cap.png"
            render_caption_card_png(
                badge=item["badge"],
                text=item["text"],
                highlights=item["highlights"],
                out_png=cap_png,
                browser_page=page,
            )
            item["caption_png"] = cap_png
            print(f"  ✓ Caption: {item['shot_id']} -> {cap_png.name}")
        browser.close()

    # 3. Encode 18 camera motion clips with Intel QSV in parallel
    print("\n[Stage 3/4] Encoding 18 camera-motion clips with Intel QSV...")
    clip_paths: list[Path] = []

    def _encode_worker(item):
        out_mp4 = clips_dir / f"{item['shot_id']}.mp4"
        build_camera_motion_clip_qsv(
            scrim_image=item["scrim_path"],
            caption_png=item["caption_png"],
            duration=item["duration"],
            pan_type=item["pan"],
            out_clip_mp4=out_mp4,
        )
        return out_mp4

    with ThreadPoolExecutor(max_workers=3) as pool:
        clip_paths = list(pool.map(_encode_worker, shot_items))

    # 4. Stream copy concat and mix master audio
    print("\n[Stage 4/4] Stream-copy concatenating sub-shots and muxing mastered audio...")
    concat_txt = out_dir / "concat_subshots.txt"
    with open(concat_txt, "w", encoding="utf-8") as f:
        for cp in clip_paths:
            f.write(f"file '{cp.resolve().as_posix()}'\n")

    master_mp4 = out_dir / "Photosynthesis_Class12_NEET_VibrantCartoon_Master.mp4"
    master_audio = master_audio_dir / "final_master.wav"

    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0", "-i", str(concat_txt),
            "-i", str(master_audio),
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest",
            str(master_mp4),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    proof_jpg = out_dir / "Photosynthesis_Class12_NEET_VibrantCartoon_Proof.jpg"
    generate_proof_sheet(proof_images, proof_jpg)

    t_render = time.monotonic() - t0
    dur = _probe_duration(master_mp4)
    print("\n" + "="*70)
    print(f" [DONE] Master Vibrant Cartoon Rendered in {t_render:.1f}s!")
    print(f"        Video: {master_mp4} ({dur:.2f}s)")
    print(f"        Proof: {proof_jpg}")
    print("="*70)

    return master_mp4, proof_jpg
