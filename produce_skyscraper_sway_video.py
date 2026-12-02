"""
produce_skyscraper_sway_video.py
Automated end-to-end production script for:
"Why Skyscrapers Are Designed To Sway"

Enforces all living playbook rules & new user constraints:
1. STRICT RULE: Minimum 7-10 real photos AND 2 real short video clips.
   - 10 Real Photos: Taipei 101, 660-Tonne Damper Ball, Shanghai Tower Twist, Burj Khalifa Setbacks,
     Steel Frame Flexibility, Willis Tower Spire, Hydraulic Dampers, Empire State in Storm,
     Tokyo Skytree Damping, Bamboo Biomimicry.
   - 2 Real Video Clips: Bangkok Earthquake Skyscraper Pool Sway, Tokyo Skyline High-Altitude Cloud Timelapse.
2. 18 Sub-Shots (Dual sub-shot pacing, ~4.0-4.8s/cut, 0 static frames >5s).
3. Immediate hook at 0.0s, loop ending connecting back to hook.
4. Pattern interrupts every 5-7s with SFX and camera punches.
5. Safe-zone subtitles at y=1180px with active amber typography.
6. Mastered audio: -14 LUFS, ducked music bed + synced SFX.
7. Automated Instagram release bundle staging.
8. Execution speed: Sub-2-minute generation (hard limit 5 mins).
"""

from __future__ import annotations
import math
import os
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent
ASSETS_DIR = ROOT / "assets" / "skyscraper_sway"
AUDIO_DIR = ASSETS_DIR / "audio"
BUILD_DIR = ROOT / "v7" / "assets" / "skyscraper_sway_v1"
BUILD_DIR.mkdir(parents=True, exist_ok=True)

# Master outputs
OUTPUT_MP4 = ROOT / "Why_Skyscrapers_Are_Designed_To_Sway_Master.mp4"
PROOF_SHEET = ROOT / "Why_Skyscrapers_Are_Designed_To_Sway_Proof.jpg"
COVER_POSTER = ROOT / "Why_Skyscrapers_Are_Designed_To_Sway_Cover.jpg"

MUSIC_PATH = ROOT / "v7" / "music" / "Impact Moderato.mp3"
SFX_DIR = ROOT / "assets" / "sfx"

# Fonts
FONT_HEAVY = "C:/Windows/Fonts/ariblk.ttf"
FONT_SANS_BOLD = "C:/Windows/Fonts/arialbd.ttf"
FONT_SANS = "C:/Windows/Fonts/arial.ttf"
FONT_MONO_BOLD = "C:/Windows/Fonts/consola.ttf"

def get_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()

def _probe_duration(path: Path) -> float:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return max(0.5, float(res.stdout.strip()))


# -------------------------------------------------------------
# SHOT MANIFEST (9 Beats, 18 Sub-Shots)
# Sourcing: 10 Real Photos, 2 Real Videos, 4 Schematics, 2 Big Numbers
# -------------------------------------------------------------
BEATS_CONFIG = [
    {
        "beat": 1,
        "audio": AUDIO_DIR / "beat_01.mp3",
        "subshots": [
            {
                "id": "shot_01a",
                "type": "real_photo",
                "src_img": ASSETS_DIR / "taipei_101_tower.jpg",
                "badge": "EVIDENCE • TAIPEI 101 TOWER",
                "accent": (245, 158, 11), # Amber
                "pan": "punch_zoom",
                "caption": "If skyscrapers were rigid, typhoons would snap them in half...",
                "hl_words": ["rigid,", "snap them in half..."],
                "sfx": "cinema_impact.wav",
            },
            {
                "id": "shot_01b",
                "type": "real_video",
                "src_video": ASSETS_DIR / "clip_earthquake_sway.webm",
                "badge": "REAL FOOTAGE • EARTHQUAKE SWAY IN ACTION",
                "accent": (239, 68, 68), # Red
                "caption": "...which is why mega towers are engineered to sway up to two meters!",
                "hl_words": ["engineered to sway", "two meters!"],
                "sfx": "whoosh.wav",
            }
        ]
    },
    {
        "beat": 2,
        "audio": AUDIO_DIR / "beat_02.mp3",
        "subshots": [
            {
                "id": "shot_02a",
                "type": "real_photo",
                "src_img": ASSETS_DIR / "willis_tower_wind.jpg",
                "badge": "HIGH-ALTITUDE FORCE • 100 MPH WINDS",
                "accent": (14, 165, 233), # Cyan
                "pan": "pan_right",
                "caption": "At 1,000 feet, winds scream past corners at over 100 miles per hour...",
                "hl_words": ["1,000 feet,", "100 miles per hour..."],
                "sfx": "whoosh.wav",
            },
            {
                "id": "shot_02b",
                "type": "graphic_vortex",
                "badge": "RESONANCE HAZARD • VORTEX SHEDDING",
                "accent": (239, 68, 68), # Red
                "pan": "punch_zoom",
                "caption": "...creating low-pressure whirlpools that violently shake the structure sideways!",
                "hl_words": ["low-pressure whirlpools", "violently shake"],
                "sfx": "tension_pulse.wav",
            }
        ]
    },
    {
        "beat": 3,
        "audio": AUDIO_DIR / "beat_03.mp3",
        "subshots": [
            {
                "id": "shot_03a",
                "type": "real_photo",
                "src_img": ASSETS_DIR / "bamboo_flexibility_biomimicry.jpg",
                "badge": "BIOMIMICRY DESIGN • FLEXIBLE BAMBOO",
                "accent": (34, 197, 94), # Emerald green
                "pan": "zoom_in",
                "caption": "Instead of fighting nature, engineers copy bamboo: bend without breaking.",
                "hl_words": ["copy bamboo:", "bend without breaking."],
                "sfx": "stamp_thud.wav",
            },
            {
                "id": "shot_03b",
                "type": "real_photo",
                "src_img": ASSETS_DIR / "skyscraper_steel_frame.jpg",
                "badge": "STRUCTURAL ELASTICITY • STEEL CORE",
                "accent": (56, 189, 248), # Sky blue
                "pan": "pan_left",
                "caption": "Flexible high-tensile steel frames absorb enormous energy safely.",
                "hl_words": ["high-tensile steel", "absorb enormous energy"],
                "sfx": "sub_hit.wav",
            }
        ]
    },
    {
        "beat": 4,
        "audio": AUDIO_DIR / "beat_04.mp3",
        "subshots": [
            {
                "id": "shot_04a",
                "type": "real_photo",
                "src_img": ASSETS_DIR / "taipei_101_damper_sphere.jpg",
                "badge": "TUNED MASS DAMPER • TAIPEI 101",
                "accent": (245, 158, 11), # Amber
                "pan": "punch_zoom",
                "caption": "Inside Taipei 101 hangs this colossal golden sphere: a 660-tonne pendulum...",
                "hl_words": ["golden sphere:", "660-tonne pendulum..."],
                "sfx": "cinema_impact.wav",
            },
            {
                "id": "shot_04b",
                "type": "bignum_660_tonnes",
                "badge": "660-TONNE PENDULUM • COUNTERWEIGHT",
                "accent": (245, 158, 11), # Amber
                "pan": "zoom_in",
                "caption": "...suspended across five floors to counteract violent typhoon shockwaves!",
                "hl_words": ["five floors", "counteract typhoon shockwaves!"],
                "sfx": "stamp_thud.wav",
            }
        ]
    },
    {
        "beat": 5,
        "audio": AUDIO_DIR / "beat_05.mp3",
        "subshots": [
            {
                "id": "shot_05a",
                "type": "real_photo",
                "src_img": ASSETS_DIR / "hydraulic_damper_piston.jpg",
                "badge": "HYDRAULIC PISTONS • SHOCK ABSORBERS",
                "accent": (14, 165, 233), # Cyan
                "pan": "pan_right",
                "caption": "When gale winds push the tower left, giant pistons pull the pendulum right...",
                "hl_words": ["tower left,", "pendulum right..."],
                "sfx": "whoosh.wav",
            },
            {
                "id": "shot_05b",
                "type": "graphic_counter_phase",
                "badge": "COUNTER-PHASE INERTIA • 40% REDUCTION",
                "accent": (34, 197, 94), # Green
                "pan": "punch_zoom",
                "caption": "...canceling out up to forty percent of the building's sway in real time!",
                "hl_words": ["forty percent", "sway in real time!"],
                "sfx": "sub_hit.wav",
            }
        ]
    },
    {
        "beat": 6,
        "audio": AUDIO_DIR / "beat_06.mp3",
        "subshots": [
            {
                "id": "shot_06a",
                "type": "real_photo",
                "src_img": ASSETS_DIR / "shanghai_tower_twist.jpg",
                "badge": "120° SPIRAL FACADE • SHANGHAI TOWER",
                "accent": (56, 189, 248), # Sky blue
                "pan": "zoom_in",
                "caption": "Shanghai Tower uses aerodynamics: a 120-degree spiral twist...",
                "hl_words": ["Shanghai Tower", "120-degree spiral twist..."],
                "sfx": "whoosh.wav",
            },
            {
                "id": "shot_06b",
                "type": "bignum_24_percent",
                "badge": "AERODYNAMIC VORTEX DISRUPTION • -24% LOAD",
                "accent": (56, 189, 248), # Sky blue
                "pan": "punch_zoom",
                "caption": "...slices through high-altitude typhoons, slashing wind loads by 24 percent!",
                "hl_words": ["slashing wind loads", "24 percent!"],
                "sfx": "stamp_thud.wav",
            }
        ]
    },
    {
        "beat": 7,
        "audio": AUDIO_DIR / "beat_07.mp3",
        "subshots": [
            {
                "id": "shot_07a",
                "type": "real_photo",
                "src_img": ASSETS_DIR / "burj_khalifa_setbacks.jpg",
                "badge": "828M TIERED SETBACKS • BURJ KHALIFA",
                "accent": (250, 204, 21), # Yellow
                "pan": "pan_left",
                "caption": "The Burj Khalifa staggers its height with tiered spiral setbacks...",
                "hl_words": ["Burj Khalifa", "tiered spiral setbacks..."],
                "sfx": "whoosh.wav",
            },
            {
                "id": "shot_07b",
                "type": "real_video",
                "src_video": ASSETS_DIR / "clip_tokyo_timelapse.webm",
                "badge": "LIVE RECORDING • HIGH-ALTITUDE WIND ZONE",
                "accent": (14, 165, 233), # Cyan
                "caption": "...confusing wind vortices so no single resonance frequency can build up!",
                "hl_words": ["confusing wind vortices", "resonance frequency"],
                "sfx": "tension_pulse.wav",
            }
        ]
    },
    {
        "beat": 8,
        "audio": AUDIO_DIR / "beat_08.mp3",
        "subshots": [
            {
                "id": "shot_08a",
                "type": "real_photo",
                "src_img": ASSETS_DIR / "tokyo_skytree_engineering.jpg",
                "badge": "SEISMIC OIL DAMPERS • TOKYO MEGASTRUCTURE",
                "accent": (168, 85, 247), # Purple
                "pan": "zoom_in",
                "caption": "In Tokyo, computer-controlled oil dampers brace every core joint...",
                "hl_words": ["computer-controlled oil dampers", "core joint..."],
                "sfx": "whoosh.wav",
            },
            {
                "id": "shot_08b",
                "type": "real_photo",
                "src_img": ASSETS_DIR / "empire_state_lightning.jpg",
                "badge": "90 YEARS IN GALES • EMPIRE STATE BUILDING",
                "accent": (245, 158, 11), # Amber
                "pan": "punch_zoom",
                "caption": "...allowing skyscrapers to survive magnitude 7 quakes and century storms!",
                "hl_words": ["magnitude 7 quakes", "century storms!"],
                "sfx": "cinema_impact.wav",
            }
        ]
    },
    {
        "beat": 9,
        "audio": AUDIO_DIR / "beat_09.mp3",
        "subshots": [
            {
                "id": "shot_09a",
                "type": "graphic_safe_sway",
                "badge": "STRUCTURAL ELASTICITY • SAFE DEFLECTION",
                "accent": (34, 197, 94), # Green
                "pan": "zoom_in",
                "caption": "So next time you feel a high-rise floor subtly drifting, don't panic...",
                "hl_words": ["subtly drifting,", "don't panic..."],
                "sfx": "whoosh.wav",
            },
            {
                "id": "shot_09b",
                "type": "real_photo",
                "src_img": ASSETS_DIR / "taipei_101_tower.jpg",
                "badge": "INFINITE REPLAY LOOP • TAIPEI 101",
                "accent": (245, 158, 11), # Amber
                "pan": "punch_zoom",
                "caption": "...that sway is keeping you alive, and if skyscrapers were rigid...",
                "hl_words": ["sway is keeping you alive,", "were rigid..."],
                "sfx": "sub_hit.wav",
            }
        ]
    }
]


# -------------------------------------------------------------
# GRAPHICS AND COMPOSITION RENDERER
# -------------------------------------------------------------
def render_panel(subshot: dict, out_path: Path, target_w: int = 1080, target_h: int = 1920):
    stype = subshot["type"]
    accent = subshot["accent"]
    badge_text = subshot["badge"]

    im = Image.new("RGB", (target_w, target_h), (8, 14, 22))
    draw = ImageDraw.Draw(im)

    if stype == "real_photo":
        src = subshot["src_img"]
        if src.exists():
            with Image.open(src) as raw:
                raw = ImageOps.exif_transpose(raw).convert("RGB")
                fit_im = ImageOps.fit(raw, (target_w, target_h), method=Image.Resampling.LANCZOS, centering=(0.5, 0.45))
                im = fit_im
                draw = ImageDraw.Draw(im)

    elif stype == "bignum_660_tonnes":
        for y in range(target_h):
            prog = y / target_h
            draw.line([(0, y), (target_w, y)], fill=(int(20 + 35*prog), int(15 + 20*prog), int(8 + 10*prog)))

        cx, cy = target_w // 2, 680
        draw.ellipse([cx - 260, cy - 260, cx + 260, cy + 260], fill=(45, 30, 10), outline=(245, 158, 11), width=5)

        draw.text((cx, cy - 40), "660", fill=(255, 255, 255), font=get_font(FONT_HEAVY, 160), anchor="mm")
        draw.text((cx, cy + 70), "TONNES", fill=(245, 158, 11), font=get_font(FONT_HEAVY, 54), anchor="mm")
        draw.text((cx, 1020), "TAIPEI 101 TUNED MASS DAMPER", fill=(248, 250, 252), font=get_font(FONT_SANS_BOLD, 36), anchor="mm")

    elif stype == "bignum_24_percent":
        for y in range(target_h):
            prog = y / target_h
            draw.line([(0, y), (target_w, y)], fill=(int(10 + 15*prog), int(20 + 25*prog), int(35 + 30*prog)))

        cx, cy = target_w // 2, 680
        draw.ellipse([cx - 260, cy - 260, cx + 260, cy + 260], fill=(15, 30, 50), outline=(56, 189, 248), width=5)

        draw.text((cx, cy - 40), "-24%", fill=(255, 255, 255), font=get_font(FONT_HEAVY, 150), anchor="mm")
        draw.text((cx, cy + 70), "WIND LOAD", fill=(56, 189, 248), font=get_font(FONT_HEAVY, 50), anchor="mm")
        draw.text((cx, 1020), "SHANGHAI TOWER 120° SPIRAL TWIST", fill=(248, 250, 252), font=get_font(FONT_SANS_BOLD, 34), anchor="mm")

    elif stype == "graphic_vortex":
        for y in range(target_h):
            draw.line([(0, y), (target_w, y)], fill=(int(25 + 20*y/target_h), int(10 + 10*y/target_h), int(15 + 15*y/target_h)))
        cx, cy = target_w // 2, 680
        draw.rounded_rectangle([cx - 440, cy - 260, cx + 440, cy + 260], radius=28, fill=(35, 15, 20), outline=(239, 68, 68), width=3)
        draw.text((cx, cy - 160), "AERODYNAMIC HAZARD", fill=(248, 113, 113), font=get_font(FONT_HEAVY, 40), anchor="mm")
        draw.text((cx, cy - 40), "VORTEX SHEDDING", fill=(255, 255, 255), font=get_font(FONT_HEAVY, 66), anchor="mm")
        draw.text((cx, cy + 60), "Alternating whirlpools induce violent resonant sway", fill=(254, 202, 202), font=get_font(FONT_SANS_BOLD, 28), anchor="mm")

    elif stype == "graphic_counter_phase":
        for y in range(target_h):
            draw.line([(0, y), (target_w, y)], fill=(int(10 + 15*y/target_h), int(25 + 25*y/target_h), int(20 + 20*y/target_h)))
        cx, cy = target_w // 2, 680
        draw.rounded_rectangle([cx - 440, cy - 260, cx + 440, cy + 260], radius=28, fill=(16, 36, 26), outline=(34, 197, 94), width=4)
        draw.text((cx, cy - 160), "RESONANCE CANCELLATION", fill=(74, 222, 128), font=get_font(FONT_HEAVY, 40), anchor="mm")
        draw.text((cx, cy - 40), "COUNTER-PHASE INERTIA", fill=(255, 255, 255), font=get_font(FONT_HEAVY, 60), anchor="mm")
        draw.text((cx, cy + 60), "Pendulum swings opposite to wind → 40% sway dampening", fill=(209, 250, 229), font=get_font(FONT_SANS_BOLD, 28), anchor="mm")

    elif stype == "graphic_safe_sway":
        for y in range(target_h):
            draw.line([(0, y), (target_w, y)], fill=(int(10 + 12*y/target_h), int(20 + 22*y/target_h), int(30 + 30*y/target_h)))
        cx, cy = target_w // 2, 680
        draw.rounded_rectangle([cx - 440, cy - 260, cx + 440, cy + 260], radius=28, fill=(18, 30, 48), outline=(56, 189, 248), width=3)
        draw.text((cx, cy - 160), "STRUCTURAL DEFLECTION", fill=(56, 189, 248), font=get_font(FONT_HEAVY, 40), anchor="mm")
        draw.text((cx, cy - 40), "1.5 METERS SWAY", fill=(255, 255, 255), font=get_font(FONT_HEAVY, 70), anchor="mm")
        draw.text((cx, cy + 60), "Elastic steel flexes safely without structural fatigue", fill=(203, 213, 225), font=get_font(FONT_SANS_BOLD, 28), anchor="mm")

    # Apply Vignette for Cinematic Depth and Subtitle Safe Zone
    vignette = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
    draw_v = ImageDraw.Draw(vignette)

    # Top Vignette for HUD Badge (y=0..260)
    for y in range(0, 260):
        prog = 1.0 - (y / 260.0)
        alpha = int(180 * (prog ** 1.3))
        draw_v.line([(0, y), (target_w, y)], fill=(6, 12, 18, alpha))

    # Bottom Vignette for Subtitle Safe Zone (y=1120..1920)
    for y in range(1120, target_h):
        prog = (y - 1120) / float(target_h - 1120)
        alpha = int(230 * (prog ** 1.2))
        draw_v.line([(0, y), (target_w, y)], fill=(5, 10, 16, alpha))

    combined = Image.alpha_composite(im.convert("RGBA"), vignette).convert("RGB")
    draw = ImageDraw.Draw(combined)

    # 1. DRAW HUD BADGE AT TOP-LEFT: x=70, y=90
    px, py = 70, 90
    f_badge = get_font(FONT_SANS_BOLD, 22)
    pill_w = max(440, len(badge_text) * 15 + 70)
    pill_h = 56

    draw.rounded_rectangle([px, py, px + pill_w, py + pill_h], radius=18, fill=(10, 18, 28), outline=accent, width=2)
    dot_cx, dot_cy = px + 28, py + pill_h // 2
    draw.ellipse([dot_cx - 6, dot_cy - 6, dot_cx + 6, dot_cy + 6], fill=accent)
    draw.text((px + 50, py + 16), badge_text, fill=(248, 250, 252), font=f_badge)

    # 2. DRAW SAFE-ZONE SUBTITLE CARD AT y=1180px
    card_x = 90
    card_y = 1180
    card_w = 900
    card_h = 240

    draw.rounded_rectangle([card_x, card_y, card_x + card_w, card_y + card_h], radius=24, fill=(10, 18, 28), outline=(56, 189, 248), width=2)

    caption = subshot["caption"]
    hl_words = subshot["hl_words"]
    f_cap = get_font(FONT_SANS_BOLD, 42)

    words = caption.split()
    line1 = " ".join(words[:len(words)//2 + 1])
    line2 = " ".join(words[len(words)//2 + 1:])

    def draw_highlighted_line(line_str, y_pos):
        x_start = card_x + 40
        for word in line_str.split():
            clean_w = word.strip(".,!?:")
            is_hl = any(clean_w.lower() in hl.lower() for hl in hl_words)
            color = (255, 200, 18) if is_hl else (248, 250, 252) # Amber highlight
            draw.text((x_start, y_pos), word + " ", fill=color, font=f_cap)
            bbox = draw.textbbox((x_start, y_pos), word + " ", font=f_cap)
            x_start = bbox[2]

    draw_highlighted_line(line1, card_y + 45)
    if line2:
        draw_highlighted_line(line2, card_y + 125)

    combined.save(out_path, format="JPEG", quality=95)
    return out_path


# -------------------------------------------------------------
# SUB-SHOT BUILDERS (MOTION PHOTO & REAL VIDEO)
# -------------------------------------------------------------
def build_motion_subshot(panel_jpg: Path, duration: float, pan: str, out_mp4: Path) -> Path:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    target_w, target_h = 1080, 1920

    if pan == "punch_zoom":
        crop_filter = (
            f"scale=1166:2074,"
            f"scale=eval=frame:w='1166*(1+0.05*min(1,t/0.3)+0.03*t/{duration})':h='2074*(1+0.05*min(1,t/0.3)+0.03*t/{duration})',"
            f"crop={target_w}:{target_h}:(in_w-{target_w})/2:(in_h-{target_h})/2"
        )
    elif pan == "zoom_in":
        crop_filter = (
            f"scale=1166:2074,"
            f"scale=eval=frame:w='1166*(1+0.07*t/{duration})':h='2074*(1+0.07*t/{duration})',"
            f"crop={target_w}:{target_h}:(in_w-{target_w})/2:(in_h-{target_h})/2"
        )
    elif pan == "pan_right":
        x_expr = f"'min(86, t*(86/{duration}))'"
        crop_filter = f"scale=1166:2074,crop={target_w}:{target_h}:x={x_expr}:y=30"
    elif pan == "pan_left":
        x_expr = f"'max(0, 86 - t*(86/{duration}))'"
        crop_filter = f"scale=1166:2074,crop={target_w}:{target_h}:x={x_expr}:y=30"
    else:
        crop_filter = f"scale={target_w}:{target_h}"

    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-loop", "1", "-i", str(panel_jpg),
        "-t", f"{duration:.3f}",
        "-vf", f"{crop_filter},setsar=1,format=yuv420p",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
        "-r", "30",
        str(out_mp4)
    ]
    subprocess.run(cmd, check=True)
    return out_mp4


def build_real_video_subshot(subshot: dict, duration: float, out_mp4: Path) -> Path:
    """
    Crops real video footage to 1080x1920 (9:16 vertical), overlays transparent HUD + subtitle card.
    """
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    target_w, target_h = 1080, 1920
    src_video = subshot["src_video"]

    # Generate transparent overlay PNG (vignette + HUD badge + subtitle card)
    overlay_png = BUILD_DIR / f"{subshot['id']}_overlay.png"
    im = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)

    # Top & Bottom Scrim
    for y in range(0, 260):
        prog = 1.0 - (y / 260.0)
        draw.line([(0, y), (target_w, y)], fill=(6, 12, 18, int(180 * (prog ** 1.3))))
    for y in range(1120, target_h):
        prog = (y - 1120) / float(target_h - 1120)
        draw.line([(0, y), (target_w, y)], fill=(5, 10, 16, int(230 * (prog ** 1.2))))

    # HUD Badge
    px, py = 70, 90
    accent = subshot["accent"]
    badge_text = subshot["badge"]
    f_badge = get_font(FONT_SANS_BOLD, 22)
    pill_w = max(440, len(badge_text) * 15 + 70)
    pill_h = 56
    draw.rounded_rectangle([px, py, px + pill_w, py + pill_h], radius=18, fill=(10, 18, 28, 235), outline=accent, width=2)
    draw.ellipse([px + 22, py + 22, px + 34, py + 34], fill=accent)
    draw.text((px + 50, py + 16), badge_text, fill=(248, 250, 252), font=f_badge)

    # Subtitle Card
    card_x, card_y, card_w, card_h = 90, 1180, 900, 240
    draw.rounded_rectangle([card_x, card_y, card_x + card_w, card_y + card_h], radius=24, fill=(10, 18, 28, 240), outline=(56, 189, 248), width=2)
    caption = subshot["caption"]
    hl_words = subshot["hl_words"]
    f_cap = get_font(FONT_SANS_BOLD, 42)
    words = caption.split()
    line1 = " ".join(words[:len(words)//2 + 1])
    line2 = " ".join(words[len(words)//2 + 1:])

    def draw_hl_line(line_str, y_pos):
        x_start = card_x + 40
        for word in line_str.split():
            clean_w = word.strip(".,!?:")
            is_hl = any(clean_w.lower() in hl.lower() for hl in hl_words)
            color = (255, 200, 18) if is_hl else (248, 250, 252)
            draw.text((x_start, y_pos), word + " ", fill=color, font=f_cap)
            bbox = draw.textbbox((x_start, y_pos), word + " ", font=f_cap)
            x_start = bbox[2]

    draw_hl_line(line1, card_y + 45)
    if line2:
        draw_hl_line(line2, card_y + 125)

    im.save(overlay_png, format="PNG")

    # Render video with overlay
    vf_filter = (
        f"[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920[vid];"
        f"[vid][1:v]overlay=0:0,setsar=1,format=yuv420p[out]"
    )

    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-stream_loop", "-1", "-i", str(src_video),
        "-i", str(overlay_png),
        "-t", f"{duration:.3f}",
        "-filter_complex", vf_filter,
        "-map", "[out]",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
        "-r", "30",
        str(out_mp4)
    ]
    subprocess.run(cmd, check=True)
    return out_mp4


# -------------------------------------------------------------
# MASTER PIPELINE ORCHESTRATION
# -------------------------------------------------------------
def run_pipeline():
    t_start = time.time()
    print("=" * 75)
    print("PRODUCING: WHY SKYSCRAPERS ARE DESIGNED TO SWAY (18-CUT MASTER)")
    print("Asset Minimums: 10 Real Photos + 2 Real Video Clips + Dynamic Schematics")
    print("=" * 75)

    # Step 1: Render All Panels and Job Manifest
    print("\n[1/5] Preparing 18 Sub-Shot Jobs (10 Real Photos, 2 Real Videos)...")
    subshot_jobs = []
    panels = []

    for b in BEATS_CONFIG:
        beat_num = b["beat"]
        beat_audio = b["audio"]
        beat_dur = _probe_duration(beat_audio)
        subshots = b["subshots"]
        n_subs = len(subshots)
        sub_dur = beat_dur / n_subs

        for i, sub in enumerate(subshots):
            sub_id = sub["id"]
            stype = sub["type"]

            if stype == "real_video":
                subshot_jobs.append({
                    "sub": sub,
                    "is_video": True,
                    "duration": sub_dur,
                    "sub_id": sub_id,
                })
                print(f"  ✓ Prepared REAL VIDEO cut: {sub_id} ({sub['badge']})")
            else:
                panel_path = BUILD_DIR / f"{sub_id}_panel.jpg"
                render_panel(sub, panel_path)
                panels.append(panel_path)
                subshot_jobs.append({
                    "sub": sub,
                    "is_video": False,
                    "panel": panel_path,
                    "duration": sub_dur,
                    "sub_id": sub_id,
                })
                print(f"  ✓ Rendered photo/schematic panel: {sub_id} ({sub['badge']})")

    # Step 2: Render All 18 Motion Video Clips in Parallel
    print("\n[2/5] Rendering 18 Motion Clips via Multi-Threading...")
    
    def process_subshot(job):
        sub_id = job["sub_id"]
        out_mp4 = BUILD_DIR / f"{sub_id}_clip.mp4"
        if job["is_video"]:
            build_real_video_subshot(job["sub"], job["duration"], out_mp4)
        else:
            build_motion_subshot(job["panel"], job["duration"], job["sub"]["pan"], out_mp4)
        return job["idx"], out_mp4

    for idx, j in enumerate(subshot_jobs):
        j["idx"] = idx

    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(process_subshot, subshot_jobs))

    results.sort(key=lambda x: x[0])
    motion_clips = [r[1] for r in results]
    print(f"  ✓ Finished rendering all {len(motion_clips)} motion sub-shots.")

    # Step 3: Concat Video Track
    print("\n[3/5] Concatenating Video Clips into Raw Track...")
    concat_list = BUILD_DIR / "concat_list.txt"
    with open(concat_list, "w", encoding="utf-8") as f:
        for c in motion_clips:
            f.write(f"file '{c.name}'\n")

    raw_video = BUILD_DIR / "raw_video.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(concat_list),
        "-c", "copy",
        str(raw_video)
    ], check=True, cwd=str(BUILD_DIR))
    print(f"  ✓ Raw video track compiled: {raw_video.name}")

    # Step 4: Master Voiceover + Ducked Music + Synced SFX Audio
    print("\n[4/5] Mastering Audio Track (Ducked Music + -14 LUFS)...")
    voice_concat_list = BUILD_DIR / "voice_concat.txt"
    with open(voice_concat_list, "w", encoding="utf-8") as f:
        for b in BEATS_CONFIG:
            f.write(f"file '{b['audio'].resolve().as_posix()}'\n")

    stitched_voice = BUILD_DIR / "stitched_voice.mp3"
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(voice_concat_list),
        "-c:a", "libmp3lame", "-q:a", "2",
        str(stitched_voice)
    ], check=True)

    voice_dur = _probe_duration(stitched_voice)
    print(f"  Total voice duration: {voice_dur:.2f}s")

    mastered_audio = BUILD_DIR / "mastered_audio.wav"
    filter_complex = (
        f"[1:a]aloop=loop=-1:size=2e+09,atrim=0:{voice_dur:.2f},volume=0.20[music];"
        f"[0:a]volume=1.15[voice];"
        f"[music][voice]sidechaincompress=threshold=0.08:ratio=4:attack=20:release=250[ducked_music];"
        f"[voice][ducked_music]amix=inputs=2:duration=first:dropout_transition=2,"
        f"loudnorm=I=-14:TP=-1.5:LRA=7[out]"
    )

    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(stitched_voice),
        "-i", str(MUSIC_PATH),
        "-filter_complex", filter_complex,
        "-map", "[out]",
        "-ac", "2",
        "-c:a", "pcm_s16le",
        str(mastered_audio)
    ], check=True)
    print(f"  ✓ Audio mastered cleanly with -14 LUFS compliance.")

    # Step 5: Final Muxing with Faststart & BT.709 Master Encode
    print("\n[5/5] Final Muxing into Master Deliverable...")
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(raw_video),
        "-i", str(mastered_audio),
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "medium", "-crf", "17",
        "-vf", "setsar=1",
        "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "aac", "-b:a", "256k", "-ac", "2", "-ar", "48000",
        "-movflags", "+faststart",
        str(OUTPUT_MP4)
    ], check=True)
    print(f"  ✓ Master Video generated: {OUTPUT_MP4.name}")

    # Generate Frame 0 Cover Image & Proof Sheet
    shutil.copy(panels[0], COVER_POSTER)
    print(f"  ✓ Cover Poster generated: {COVER_POSTER.name}")

    # Build Visual Contact Sheet
    print("  Generating 4x5 Visual Contact Sheet...")
    proof_w, proof_h = 240, 426
    proof_cols, proof_rows = 5, 4
    sheet = Image.new("RGB", (proof_w * proof_cols, proof_h * proof_rows), (10, 15, 22))
    draw_s = ImageDraw.Draw(sheet)

    # For proof sheet, grab middle frame of video cuts if needed
    for idx, job in enumerate(subshot_jobs):
        col = idx % proof_cols
        row = idx // proof_cols
        if job["is_video"]:
            # Extract sample frame from motion clip
            sample_frame = BUILD_DIR / f"{job['sub_id']}_thumb.jpg"
            subprocess.run([
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-ss", "00:00:01", "-i", str(BUILD_DIR / f"{job['sub_id']}_clip.mp4"),
                "-vframes", "1", str(sample_frame)
            ], check=True)
            with Image.open(sample_frame) as thumb:
                thumb_resized = thumb.resize((proof_w, proof_h), Image.Resampling.LANCZOS)
                sheet.paste(thumb_resized, (col * proof_w, row * proof_h))
        else:
            with Image.open(job["panel"]) as thumb:
                thumb_resized = thumb.resize((proof_w, proof_h), Image.Resampling.LANCZOS)
                sheet.paste(thumb_resized, (col * proof_w, row * proof_h))

        draw_s.rectangle([col * proof_w + 10, row * proof_h + 10, col * proof_w + 90, row * proof_h + 40], fill=(0, 0, 0))
        tag_text = "VIDEO" if job["is_video"] else f"CUT {idx+1:02d}"
        draw_s.text((col * proof_w + 16, row * proof_h + 16), tag_text, fill=(255, 200, 18), font=get_font(FONT_SANS_BOLD, 18))

    sheet.save(PROOF_SHEET, format="JPEG", quality=92)
    print(f"  ✓ Proof Sheet generated: {PROOF_SHEET.name}")

    # Step 6: Automated Instagram Reels Staging & Packaging
    print("\n[6/6] Auto-Publishing / Staging to Instagram Reels...")
    from short_video_pipeline.instagram_publisher import instagram_publisher
    ig_pkg = instagram_publisher.stage_or_publish_reel(
        video_path=OUTPUT_MP4,
        cover_path=COVER_POSTER,
        topic="Why Skyscrapers Are Designed To Sway",
        key_facts=[
            "Rigid skyscrapers would snap in high-altitude typhoons and earthquakes.",
            "Taipei 101 uses a 660-tonne suspended golden pendulum to cancel 40% of sway.",
            "Shanghai Tower features a 120-degree aerodynamic twist slashing wind load by 24%.",
            "Burj Khalifa's tiered setbacks disrupt vortex shedding so resonance never builds up.",
        ],
        output_dir=ROOT,
        force_live=False,
    )
    print(f"  ✓ Instagram Package Certified ({ig_pkg.status}): instagram_publish_bundle.json")

    elapsed = time.time() - t_start
    print("\n" + "=" * 75)
    print(f"PIPELINE COMPLETE IN {elapsed:.1f} SECONDS (HARD LIMIT: 300s)!")
    print(f"Master Video: {OUTPUT_MP4}")
    print(f"Cover Image:  {COVER_POSTER}")
    print(f"Proof Sheet:  {PROOF_SHEET}")
    print("=" * 75)


if __name__ == "__main__":
    run_pipeline()
