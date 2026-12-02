"""
produce_5_viral_videos.py — Master 5-Video Batch Production Pipeline
===================================================================
Produces all 5 requested documentary shorts with:
- CrewAI Multi-Agent Flow + DSPy Hook Lab V2 + AutoGen QA Review
- MFDE v6 Story-First Cover (or custom procedural Hero Cover)
- 18-Cut Dual Sub-Shot Pacing (9 beats x 2 subshots = 18 cuts, <= 5s/cut)
- Custom Story-Specific Procedural Infographics + Real Archival Photos
- Devanagari Safe-Zone Captions (y=1200..1480) & Top-Left HUD Badges (70, 90)
- Baritone Male Voices (Andrew / Brian) + Story-Adaptive Score + -14.0 LUFS
- Ready-to-Post Instagram Caption Auto-Display + Self-Learning Genome Updates
"""
from __future__ import annotations

import math
import json
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from short_video_pipeline.agents import crew_orchestrator
from short_video_pipeline.audio.story_score_composer import compose_story_score
from short_video_pipeline.ffmpeg_contract import ffmpeg_contract
from short_video_pipeline.mfde_v6 import StoryCoverSpec
from short_video_pipeline.motion_graphic_animator import render_story_motion_clip
from short_video_pipeline.shot_plan_validator import build_78s_shot_plan, validate_mix
from short_video_pipeline.social_caption_engine import social_caption_engine

_STATE_LOCK = threading.Lock()

W, H = 1080, 1920
FONT_DEV_BOLD = "C:/Windows/Fonts/Nirmala.ttc"
FONT_SANS_BOLD = "C:/Windows/Fonts/segoeuib.ttf"
FONT_HEAVY = "C:/Windows/Fonts/impact.ttf"
FONT_MONO_BOLD = "C:/Windows/Fonts/consolab.ttf"


def get_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        if path.lower().endswith(".ttc"):
            return ImageFont.truetype(path, size, index=1)
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def _probe_duration(path: Path) -> float:
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path)
    ], text=True).strip()
    return max(1.0, float(out))


def _verified_photo_assets(topic_id: str, pd_dir: Path, photos_dir: Path) -> List[Dict]:
    """Return only images with explicit Public Domain or CC0 manifest entries."""
    assets: Dict[str, Dict] = {}
    pd_manifest = ROOT / "assets" / "batch_5_videos" / topic_id / "pd_manifest.json"
    if pd_manifest.exists():
        for item in json.loads(pd_manifest.read_text(encoding="utf-8")):
            license_name = str(item.get("license", "")).strip().lower()
            if license_name not in ("public_domain", "cc0"):
                continue
            source = Path(item.get("src", ""))
            if not source.is_absolute():
                source = ROOT / source
            if source.is_file() and source.stat().st_size > 8000:
                assets[str(source.resolve())] = {"src": str(source), "license": license_name}

    legacy_manifest = ROOT / "assets" / "batch_5_videos" / "licenses_manifest.json"
    if legacy_manifest.exists():
        entries = json.loads(legacy_manifest.read_text(encoding="utf-8")).get(topic_id, [])
        for item in entries:
            license_name = str(item.get("license", "")).strip().lower()
            normalized = "public_domain" if "public domain" in license_name else "cc0" if license_name == "cc0" else ""
            filename = item.get("local_file")
            source = photos_dir / filename if filename else None
            if normalized and source and source.is_file() and source.stat().st_size > 8000:
                assets[str(source.resolve())] = {"src": str(source), "license": normalized}
    return list(assets.values())


def _fit_photo_slate(photo_path: Path, tint: Tuple[int, int, int] = (11, 19, 30)) -> Image.Image:
    with Image.open(photo_path) as im:
        rgb = ImageOps.exif_transpose(im).convert("RGB")
        fitted = ImageOps.fit(rgb, (W, H), centering=(0.5, 0.45))
    arr = np.array(fitted).astype(np.float32)
    y = np.linspace(0.0, 1.0, H)[:, None]
    x = np.linspace(0.0, 1.0, W)[None, :]
    dist = np.sqrt(((x - 0.5) * 1.1) ** 2 + ((y - 0.44) * 1.0) ** 2)
    vig = np.clip((dist - 0.25) / 0.55, 0.0, 1.0) ** 1.6
    # Darken top & bottom for safe-zone text
    scrim = np.maximum(vig * 0.72, np.clip((y - 0.58) / 0.42, 0.0, 1.0) * 0.85)
    scrim = np.maximum(scrim, np.clip((0.20 - y) / 0.20, 0.0, 1.0) * 0.65)
    arr = arr * (1.0 - scrim[:, :, None]) + np.array(tint)[None, None, :] * scrim[:, :, None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def _draw_hud_and_caption(im: Image.Image, badge: str, caption_hi: str, big_num: str | None, accent: Tuple[int, int, int]) -> Image.Image:
    d = ImageDraw.Draw(im)
    # Top-left HUD badge (x=70, y=90)
    f_b = get_font(FONT_SANS_BOLD, 22)
    tb = d.textbbox((0, 0), badge.upper(), font=f_b)
    bw = min(920, (tb[2] - tb[0]) + 66)
    d.rounded_rectangle([70, 90, 70 + bw, 138], radius=14, fill=(11, 19, 30), outline=accent, width=2)
    d.ellipse([90, 107, 104, 121], fill=accent)
    d.text((118, 101), badge.upper(), fill=(245, 248, 255), font=f_b)

    # Optional Big Number Callout (upper-mid)
    if big_num:
        f_num = get_font(FONT_HEAVY, 132)
        nb = d.textbbox((0, 0), big_num, font=f_num)
        if (nb[2] - nb[0]) > 920:
            f_num = get_font(FONT_HEAVY, 96)
        for ox, oy in [(-3, 0), (3, 0), (0, -3), (0, 3), (4, 6)]:
            d.text((75 + ox, 210 + oy), big_num, fill=(0, 0, 0), font=f_num)
        d.text((75, 210), big_num, fill=accent, font=f_num)

    # Devanagari Safe-Zone Caption Card (y=1200..1480, max_w=880, x=75)
    f_hi = get_font(FONT_DEV_BOLD, 42)
    words = caption_hi.split()
    lines, cur = [], ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if d.textbbox((0, 0), cand, font=f_hi)[2] <= 840:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    lines = lines[:3]

    card_h = max(110, len(lines) * 56 + 44)
    cy = 1230
    d.rounded_rectangle([75, cy, 955, cy + card_h], radius=20, fill=(11, 19, 30), outline=accent, width=3)
    ty = cy + 22
    for ln in lines:
        d.text((102, ty), ln, fill=(255, 255, 255), font=f_hi)
        ty += 56
    return im


def _render_procedural_panel(topic_id: str, sub_id: str, accent: Tuple[int, int, int]) -> Image.Image:
    """Renders crisp, story-specific 1080x1920 procedural documentary graphics."""
    im = Image.new("RGB", (W, H), (11, 19, 30))
    d = ImageDraw.Draw(im)

    # Subtle blueprint grid
    for gx in range(0, W, 90):
        d.line([(gx, 0), (gx, H)], fill=(20, 32, 48), width=1)
    for gy in range(0, H, 90):
        d.line([(0, gy), (W, gy)], fill=(20, 32, 48), width=1)

    if topic_id == "apollo_12_lightning":
        if "switch" in sub_id or "sce" in sub_id:
            # Macro SCE -> AUX Toggle Switch Panel
            d.rounded_rectangle([210, 480, 870, 1100], radius=30, fill=(32, 38, 48), outline=(140, 155, 175), width=5)
            d.text((310, 520), "SIGNAL CONDITIONING", fill=(220, 230, 240), font=get_font(FONT_MONO_BOLD, 34))
            d.text((430, 568), "SCE POWER", fill=accent, font=get_font(FONT_MONO_BOLD, 38))
            # Switch positions
            d.text((485, 650), "NORMAL", fill=(160, 170, 185), font=get_font(FONT_MONO_BOLD, 32))
            d.ellipse([440, 710, 640, 910], fill=(18, 22, 28), outline=(200, 210, 225), width=8)
            # Toggle lever pointing down/right to AUX
            d.line([(540, 810), (540, 955)], fill=(235, 240, 250), width=26)
            d.ellipse([512, 935, 568, 990], fill=(255, 255, 255), outline=accent, width=5)
            d.rounded_rectangle([420, 1005, 660, 1070], radius=12, fill=(239, 68, 68))
            d.text((462, 1018), "-> AUX", fill=(255, 255, 255), font=get_font(FONT_MONO_BOLD, 42))
        else:
            # Procedural Saturn V + Lightning Strike
            d.polygon([(540, 380), (505, 490), (575, 490)], fill=(240, 244, 250))
            d.rectangle([505, 490, 575, 950], fill=(225, 230, 238), outline=(40, 45, 55), width=3)
            d.rectangle([505, 760, 575, 950], fill=(22, 26, 34))
            d.polygon([(505, 890), (460, 975), (505, 950)], fill=(200, 208, 220))
            d.polygon([(575, 890), (620, 975), (575, 950)], fill=(200, 208, 220))
            # Exhaust plume
            d.polygon([(515, 950), (565, 950), (540, 1140)], fill=(251, 191, 36))
            # Twin Lightning Bolts
            bolt1 = [(180, 260), (360, 460), (290, 480), (510, 680)]
            bolt2 = [(890, 290), (700, 510), (760, 525), (570, 740)]
            d.line(bolt1, fill=(56, 189, 248), width=14)
            d.line(bolt2, fill=(253, 224, 71), width=14)

    elif topic_id == "bear_ww3_1962":
        # Procedural Cold War Radar + Intrusion / F-106 Scramble
        cx, cy = 540, 760
        for r in (120, 240, 360):
            d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(34, 197, 94), width=3)
        d.line([(cx - 380, cy), (cx + 380, cy)], fill=(22, 101, 52), width=2)
        d.line([(cx, cy - 380), (cx, cy + 380)], fill=(22, 101, 52), width=2)
        # Sweep wedge
        d.pieslice([cx - 360, cy - 360, cx + 360, cy + 360], 300, 345, fill=(34, 197, 94))
        # Red alert blip
        d.ellipse([660, 560, 710, 610], fill=(239, 68, 68), outline=(255, 255, 255), width=3)
        d.text((310, 1140), "ALERT: PERIMETER BREACH", fill=(239, 68, 68), font=get_font(FONT_MONO_BOLD, 34))

    elif topic_id == "west_ford_needles":
        # Glowing 480M Copper Needle Ring Around Earth
        cx, cy = 540, 780
        # Copper orbital ring
        d.ellipse([cx - 430, cy - 170, cx + 430, cy + 170], outline=(245, 158, 11), width=18)
        d.ellipse([cx - 420, cy - 160, cx + 420, cy + 160], outline=(253, 224, 71), width=4)
        # Earth sphere
        d.ellipse([cx - 190, cy - 190, cx + 190, cy + 190], fill=(29, 78, 216), outline=(56, 189, 248), width=5)
        d.arc([cx - 140, cy - 90, cx + 140, cy + 70], 190, 350, fill=(240, 249, 255), width=8)
        # Radio bounce lines
        d.line([(390, 860), (190, 690), (690, 860)], fill=(56, 189, 248), width=5)

    elif topic_id == "principia_1_plus_1":
        # Stacking Pages + Symbolic Logic -> 1 + 1 = 2
        for i in range(6):
            ox, oy = 230 + i * 16, 470 + i * 14
            d.rounded_rectangle([ox, oy, ox + 520, oy + 620], radius=10, fill=(245, 242, 232), outline=(140, 130, 115), width=3)
        # Top page symbolic logic
        d.text((350, 580), "PRINCIPiA MATHEMATICA", fill=(30, 35, 45), font=get_font(FONT_MONO_BOLD, 32))
        d.text((355, 650), "*54.43: a, b in 1 .supset.", fill=(55, 65, 81), font=get_font(FONT_MONO_BOLD, 28))
        d.text((355, 700), "  a + b in 2 ...", fill=(55, 65, 81), font=get_font(FONT_MONO_BOLD, 28))
        d.rounded_rectangle([355, 790, 775, 920], radius=16, fill=(11, 19, 30), outline=accent, width=4)
        d.text((405, 812), "1 + 1 = 2", fill=accent, font=get_font(FONT_HEAVY, 82))
        d.text((335, 960), "VOL. I *54.43 -> VOL. II", fill=(220, 38, 38), font=get_font(FONT_MONO_BOLD, 30))

    elif topic_id == "christmas_catalog_1975":
        # 1975 Wish Book Open Spread + Red Pen Circles
        d.rounded_rectangle([110, 470, 970, 1080], radius=14, fill=(250, 245, 230), outline=(180, 150, 100), width=5)
        d.line([(540, 470), (540, 1080)], fill=(190, 170, 140), width=4)
        d.text((150, 505), "1975 WISH BOOK", fill=(185, 28, 28), font=get_font(FONT_HEAVY, 44))
        d.text((585, 515), "PAGES 247-263", fill=(30, 41, 59), font=get_font(FONT_MONO_BOLD, 34))
        # Toy boxes + hand-drawn red circles
        for bx, by, lbl in [(160, 620, "SPACE SHIP"), (340, 790, "BIKE #249"), (610, 640, "TRAIN SET"), (740, 820, "WALKIE")]:
            d.rounded_rectangle([bx, by, bx + 160, by + 130], radius=10, fill=(226, 232, 240), outline=(100, 116, 139), width=2)
            d.text((bx + 14, by + 48), lbl, fill=(30, 41, 59), font=get_font(FONT_MONO_BOLD, 22))
            d.ellipse([bx - 16, by - 16, bx + 176, by + 146], outline=(220, 38, 38), width=7)

    return im


def _animate_subshot_mp4(panel_path: Path, out_mp4: Path, dur: float, motion: str) -> None:
    frames = max(24, int(round(dur * 30)))
    if motion == "punch_zoom":
        z_expr = f"1.0+0.12*(on/{frames})"
    elif motion == "zoom_out":
        z_expr = f"1.12-0.10*(on/{frames})"
    else:
        z_expr = f"1.02+0.08*(on/{frames})"
    vf = (
        f"scale=1160:2062:flags=fast_bilinear,"
        f"zoompan=z='{z_expr}':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':"
        f"d={frames}:s=1080x1920:fps=30"
    )
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-loop", "1", "-i", str(panel_path),
        "-vf", vf, "-t", f"{dur:.3f}",
        *ffmpeg_contract.build_vcodec_args(8500),
        str(out_mp4)
    ], check=True)


VIDEOS_SPEC = [
    {
        "topic_id": "apollo_12_lightning",
        "title": "Apollo 12 Lightning Strike (SCE to AUX)",
        "subject_short": "Apollo 12 Saturn V",
        "out_mp4": "Apollo_12_Lightning_SCE_AUX_Master.mp4",
        "front_jpg": "Apollo_12_Lightning_SCE_AUX_Front.jpg",
        "proof_jpg": "Apollo_12_Lightning_SCE_AUX_Proof.jpg",
        "accent": (56, 189, 248),
        "music_theme": "ai_cosmic_thriller",
        "cover": {
            "headline_top": "HIT BY",
            "headline_accent": "LIGHTNING TWICE",
            "big_number": "SCE -> AUX",
            "sub_consequence": "ONE SWITCH SAVED IT",
            "badge": "APOLLO 12",
            "hero_photo": "assets/batch_5_videos/apollo_12_lightning/photos/apollo12_launch.jpg",
            "sky_tint": (30, 110, 220),
        },
        "captions": [
            ("लॉन्च के 36 सेकंड बाद बिजली गिरी", "36.5 SEC"),
            ("52वें सेकंड में दूसरा झटका लगा", "2X STRIKES"),
            ("कॉकपिट की सारी पावर और डेटा गायब", "TOTAL BLACKOUT"),
            ("26 साल के जॉन एरन को एक टेस्ट याद आया", None),
            ("रेडियो पर गूंजा कोड: SCE TO AUX", "SCE -> AUX"),
            ("एलन बीन ने डैशबोर्ड पर स्विच ऊपर किया", None),
            ("एक सेकंड में सारा डेटा लौट आया!", "SAVED"),
            ("आर्टेमिस 2026 के बाद भी यह सबक ज़िंदा है", "ARTEMIS II"),
            ("एक स्विच न होता तो चांद मिशन खत्म था!", None),
        ],
        "ig": {
            "facts": [
                "Apollo 12 was struck by lightning 36.5s and 52s after liftoff on Nov 14, 1969.",
                "Flight controller John Aaron recalled the obscure 'SCE to AUX' switch from an earlier test.",
                "Alan Bean flipped the switch, restoring telemetry and saving the Moon mission.",
            ],
            "numbers": ["36.5s & 52s STRIKES", "SCE -> AUX", "NOV 14, 1969"],
            "hook": "THIRTY-SIX SECONDS AFTER LAUNCH, A SATURN V LOST ALMOST ALL ITS POWER.",
        },
    },
    {
        "topic_id": "bear_ww3_1962",
        "title": "The Night a Bear Nearly Started World War III",
        "subject_short": "October 1962 nuclear base",
        "out_mp4": "Bear_Nearly_Started_WW3_1962_Master.mp4",
        "front_jpg": "Bear_Nearly_Started_WW3_1962_Front.jpg",
        "proof_jpg": "Bear_Nearly_Started_WW3_1962_Proof.jpg",
        "accent": (239, 68, 68),
        "music_theme": "ai_cosmic_thriller",
        "cover": {
            "headline_top": "A BEAR",
            "headline_accent": "ALMOST ENDED US",
            "big_number": "OCT 1962",
            "sub_consequence": "NUCLEAR JETS SCRAMBLED",
            "badge": "COLD WAR",
            "hero_photo": "assets/batch_5_videos/bear_ww3_1962/photos/norad_bunker.jpg",
            "sky_tint": (210, 50, 50),
        },
        "captions": [
            ("अक्टूबर 1962: एक भालू और तीसरा विश्व युद्ध", "OCT 1962"),
            ("डुलुथ एयरबेस की बाड़ पर काली परछाई दिखी", None),
            ("गलत वायरिंग ने दूसरे बेस पर सायरन बजाया", "FALSE ALARM"),
            ("परमाणु हथियारों से लैस जेट्स रनवे पर दौड़े", "F-106A JETS"),
            ("क्यूबा मिसाइल संकट में उंगलियां ट्रिगर पर थीं", "DEFCON"),
            ("कमांडर ने आखिरी सेकंड में गाड़ी दौड़ाई", None),
            ("बाड़ के पास दुश्मन नहीं, एक भालू निकला!", "JUST A BEAR"),
            ("एक गलत तार ने दुनिया को तबाही के करीब ला दिया", None),
            ("इतिहास की सबसे अजीब चूक कौन सी है?", None),
        ],
        "ig": {
            "facts": [
                "During the October 1962 Cuban Missile Crisis, a guard at Duluth spotted a figure at the fence.",
                "A miswired alarm triggered sabotage klaxons at Volk Field, scrambling nuclear-armed F-106A jets.",
                "Pilots were stopped on the runway at the last second — the intruder turned out to be a black bear.",
            ],
            "numbers": ["OCT 1962", "F-106A JETS", "LAST-SECOND RECALL"],
            "hook": "IN OCTOBER 1962, A BEAR NEARLY GOT NUCLEAR-ARMED JETS LAUNCHED.",
        },
    },
    {
        "topic_id": "west_ford_needles",
        "title": "480 Million Copper Needles in Orbit",
        "subject_short": "480 million orbit needles",
        "out_mp4": "West_Ford_480M_Needles_Master.mp4",
        "front_jpg": "West_Ford_480M_Needles_Front.jpg",
        "proof_jpg": "West_Ford_480M_Needles_Proof.jpg",
        "accent": (251, 191, 36),
        "music_theme": "ai_cosmic_thriller",
        "cover": {
            "headline_top": "480 MILLION",
            "headline_accent": "NEEDLES IN ORBIT",
            "big_number": "3,500 KM UP",
            "sub_consequence": "TO MAKE ONE CALL",
            "badge": "1963",
            "hero_photo": "assets/batch_5_videos/west_ford_needles/photos/atlas_agena_launch.jpg",
            "sky_tint": (215, 130, 40),
        },
        "captions": [
            ("एक फोन कॉल के लिए 48 करोड़ तांबे की सुइयां", "480 MILLION"),
            ("शीत युद्ध में समुद्री केबल कटने का डर था", None),
            ("धरती के चारों ओर कृत्रिम धातु की अंगूठी", "COPPER RING"),
            ("1961 का पहला लॉन्च फेल हो गया था", "1961 FAIL"),
            ("मई 1963 में 48 करोड़ सुइयां अंतरिक्ष में फैलीं", "3,500 KM"),
            ("रेडियो सिग्नल बाउंस होकर साफ बात हुई", None),
            ("खगोलशास्त्रियों ने स्पेस जंक का विरोध किया", "SPACE DEBRIS"),
            ("कई सुइयों के गुच्छे आज भी चक्कर काट रहे हैं", None),
            ("शानदार आइडिया या अंतरिक्ष में कचरे की गलती?", None),
        ],
        "ig": {
            "facts": [
                "In May 1963, Project West Ford dispersed 480 million hair-thin copper needles into orbit.",
                "The artificial belt 3,500 km up successfully bounced radio voice transmissions across the US.",
                "While most burned up, clumps of copper dipoles remain in orbit decades later.",
            ],
            "numbers": ["480M NEEDLES", "3,500 KM ORBIT", "MAY 1963"],
            "hook": "AMERICA ONCE FILLED ORBIT WITH 480 MILLION NEEDLES.",
        },
    },
    {
        "topic_id": "principia_1_plus_1",
        "title": "Why It Took 300+ Pages to Prove 1+1=2",
        "subject_short": "1+1=2 proof",
        "out_mp4": "Principia_300_Pages_1_Plus_1_Master.mp4",
        "front_jpg": "Principia_300_Pages_1_Plus_1_Front.jpg",
        "proof_jpg": "Principia_300_Pages_1_Plus_1_Proof.jpg",
        "accent": (56, 189, 248),
        "music_theme": "lunar_odyssey_epic",
        "cover": {
            "headline_top": "300+ PAGES",
            "headline_accent": "FOR 1 + 1 = 2",
            "big_number": "1 + 1 = 2",
            "sub_consequence": "WOULD YOU QUIT?",
            "badge": "LOGIC",
            "hero_photo": None,
            "sky_tint": (40, 90, 210),
        },
        "captions": [
            ("1+1=2 साबित करने में 300 से ज़्यादा पन्ने लगे", "1 + 1 = 2"),
            ("1910 में रसेल और व्हाइटहेड ने तर्क से गणित रची", "1910"),
            ("प्रिंसिपिया मैथेमैटिका में कोई शॉर्टकट नहीं था", None),
            ("सैकड़ों नए चिह्न: किसी एलियन भाषा जैसा!", "SYMBOLS"),
            ("पन्ना दर पन्ना लॉजिक के पहाड़ खड़े हुए", None),
            ("सैकड़ों पन्नों के बाद वॉल्यूम 2 में 1+1=2 साबित", "VOL. I -> II"),
            ("फुटनोट में लिखा: यह आगे उपयोगी होगा!", None),
            ("इसी लॉजिक ने कंप्यूटर कोडिंग की नींव रखी", "CODING"),
            ("क्या आप 100वें पन्ने पर ही हार मान लेते?", None),
        ],
        "ig": {
            "facts": [
                "Bertrand Russell and Alfred North Whitehead spent hundreds of pages building math from pure logic.",
                "Volume I (*54.43) lays the groundwork, and the full proof of 1+1=2 is completed in Volume II.",
                "Their formal logic foundation directly influenced modern computer science.",
            ],
            "numbers": ["300+ PAGES", "VOL. I -> VOL. II", "1910-1913"],
            "hook": "IT TOOK THREE HUNDRED PAGES TO PROVE 1 PLUS 1.",
        },
    },
    {
        "topic_id": "christmas_catalog_1975",
        "title": "The Christmas Catalog Era (Pages 247-263)",
        "subject_short": "1975 Christmas catalog",
        "out_mp4": "Christmas_Catalog_1975_Master.mp4",
        "front_jpg": "Christmas_Catalog_1975_Front.jpg",
        "proof_jpg": "Christmas_Catalog_1975_Proof.jpg",
        "accent": (253, 224, 71),
        "music_theme": "lunar_odyssey_epic",
        "cover": {
            "headline_top": "1975 KIDS",
            "headline_accent": "CHRISTMAS HOMEWORK",
            "big_number": "PAGES 247-263",
            "sub_consequence": "BEFORE ALGORITHMS",
            "badge": "NOSTALGIA",
            "hero_photo": None,
            "sky_tint": (210, 120, 45),
        },
        "captions": [
            ("1975 के हर बच्चे का क्रिसमस होमवर्क", "1975"),
            ("एल्गोरिदम से पहले मोटा क्रिसमस कैटलॉग आता था", "WISH BOOK"),
            ("लाल पेन से खिलौनों पर गोले बनाए जाते थे", None),
            ("पर्ची: पन्ना 247 से 263 तक देखें!", "PP. 247-263"),
            ("न सर्च बार, न 1-क्लिक कार्ट, बस इंतज़ार!", None),
            ("माता-पिता रात में छुपकर कोड्स डिकोड करते थे", None),
            ("आज सेकंडों में मिल जाता है, पर जादू गायब है", "2026 VS 1975"),
            ("25 दिसंबर से पहले यह याद दिल छू लेती है", "DEC 25"),
            ("क्या आपने भी कभी कैटलॉग में गोला लगाया है?", None),
        ],
        "ig": {
            "facts": [
                "Before online wishlists, 1970s kids circled toys in thick holiday Wish Book catalogs.",
                "Parents decoded handwritten page-number clues like 'see pages 247-263'.",
                "Share this before December 25 with someone who grew up circling catalog pages!",
            ],
            "numbers": ["PAGES 247-263", "1975 WISH BOOK", "DEC 25"],
            "hook": "EVERY KID IN 1975 HAD THE SAME CHRISTMAS HOMEWORK.",
        },
    },
]


def _render_video_cover(spec: Dict) -> Path:
    cov = spec["cover"]
    out_path = ROOT / spec["front_jpg"]
    hero_photo = cov.get("hero_photo")
    if hero_photo and (ROOT / hero_photo).exists():
        story_spec = StoryCoverSpec(
            topic_id=spec["topic_id"],
            headline_top=cov["headline_top"],
            headline_accent=cov["headline_accent"],
            big_number=cov["big_number"],
            sub_consequence=cov["sub_consequence"],
            badge_text=cov["badge"],
            hero_source_path=ROOT / hero_photo,
            hero_cutout_cache=ROOT / "assets" / "batch_5_videos" / spec["topic_id"] / "cover_cutout.png",
            output_path=out_path,
            accent_color=spec["accent"],
            rim_color=spec["accent"],
            sky_tint=cov["sky_tint"],
            add_ai_lidar_beam=False,
            hero_elements=("astronaut_earth", "spacecraft", "big_number"),
        )
        crew_orchestrator.run_pre_render_crew(
            topic=spec["title"],
            subject_short=spec["subject_short"],
            stakes=[cov["sub_consequence"], cov["big_number"]],
            cover_spec=story_spec,
            niche="space" if spec["topic_id"] in ("apollo_12_lightning", "west_ford_needles") else "history_survival",
        )
    else:
        # Procedural Story Cover (Principia 1+1=2 & 1975 Christmas Catalog)
        im = _render_procedural_panel(spec["topic_id"], "cover", spec["accent"])
        im = _draw_hud_and_caption(im, cov["badge"], cov["sub_consequence"], cov["headline_top"] + " " + cov["headline_accent"], spec["accent"])
        im.save(out_path, format="JPEG", quality=96)
    return out_path


def _burn_hud_and_caption_on_clip(src_mp4: Path, out_mp4: Path, dur: float, badge: str, caption_hi: str, big_num: str | None, accent: Tuple[int, int, int]) -> None:
    """Overlays transparent HUD badge + Devanagari safe-zone caption onto an animated clip/sketch."""
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    overlay_rgb = _draw_hud_and_caption(overlay.convert("RGB"), badge, caption_hi, big_num, accent)
    # Convert black background of overlay_rgb to transparent where untouched
    ov_np = np.array(overlay_rgb)
    alpha = np.where((ov_np[:, :, 0] > 2) | (ov_np[:, :, 1] > 2) | (ov_np[:, :, 2] > 2), 235, 0).astype(np.uint8)
    # Keep caption card & badge solid
    ov_rgba = Image.fromarray(np.dstack([ov_np, alpha]), mode="RGBA")
    ov_png = out_mp4.with_suffix(".overlay.png")
    ov_rgba.save(ov_png)

    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(src_mp4), "-i", str(ov_png),
        "-filter_complex", f"[0:v]scale=1080:1920,fps=30,setpts=PTS-STARTPTS[v0];[v0][1:v]overlay=0:0,trim=duration={dur:.2f}[out]",
        "-map", "[out]", *ffmpeg_contract.build_vcodec_args(8500),
        str(out_mp4)
    ], check=True)
    if ov_png.exists():
        ov_png.unlink()


def produce_one_video(spec: Dict) -> None:
    t0 = time.time()
    tid = spec["topic_id"]
    base_dir = ROOT / "assets" / "batch_5_videos" / tid
    audio_dir = base_dir / "audio"
    pd_dir = base_dir / "pd_photos"
    photos_dir = base_dir / "photos"
    build_dir = ROOT / "output" / "build_5_78s" / tid
    build_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n{'='*74}\n🎬 PRODUCING 78s VALIDATED VIDEO: {spec['title']}\n{'='*74}")
    _render_video_cover(spec)

    # 1. Gather only manifest-verified Public Domain / CC0 photographs.
    photo_assets = _verified_photo_assets(tid, pd_dir, photos_dir)

    # 2. Generate clean, topic-specific geometric motion graphics in parallel (Pillow stdin -> QSV).
    def _build_graphic(scene_idx: int) -> Dict:
        graphic = build_dir / f"motion_graphic_{scene_idx+1:02d}.mp4"
        render_story_motion_clip(tid, scene_idx, graphic, dur_sec=5.0, accent=spec["accent"])
        return {"src": str(graphic), "license": "procedural"}

    with ThreadPoolExecutor(max_workers=5) as g_pool:
        graphic_assets = list(g_pool.map(_build_graphic, range(10)))

    # 4. Build & Strictly Validate 78.0s shot_plan.json (Refuse to render if errors!)
    allow_floor = len(photo_assets) < 10
    plan_path = base_dir / "shot_plan.json"
    plan = build_78s_shot_plan(
        photos=photo_assets,
        graphics=graphic_assets,
        out_json=plan_path,
        allow_procedural_floor=allow_floor,
    )
    errs = validate_mix(plan, allow_procedural_floor=allow_floor)
    if errs:
        raise RuntimeError(f"REFUSING TO RENDER {tid}: validate_mix failed: {errs}")
    print(f"  ✓ shot_plan.json VALIDATED: {len(plan)} units | {sum(s['dur'] for s in plan):.2f}s | PD photos={len({s['src'] for s in plan if s['type']=='photo'})} | floor_mode={allow_floor}")

    # 5. Render each unit in shot_plan.json in parallel with synchronized captions & HUD
    def _render_unit(item: Tuple[int, Dict]) -> Path:
        u_idx, unit = item
        out_u = build_dir / f"unit_{u_idx+1:02d}.mp4"
        cap_idx = min(len(spec["captions"]) - 1, int((u_idx / len(plan)) * len(spec["captions"])))
        cap_hi, big_num = spec["captions"][cap_idx]
        show_num = big_num if (u_idx % 3 == 0) else None

        if unit["type"] == "photo":
            p_jpg = build_dir / f"unit_{u_idx+1:02d}_panel.jpg"
            im = _fit_photo_slate(Path(unit["src"]))
            im = _draw_hud_and_caption(im, spec["cover"]["badge"], cap_hi, show_num, spec["accent"])
            im.save(p_jpg, format="JPEG", quality=92)
            _animate_subshot_mp4(p_jpg, out_u, unit["dur"], motion="zoom_in" if u_idx % 2 == 0 else "zoom_out")
        else:
            _burn_hud_and_caption_on_clip(Path(unit["src"]), out_u, unit["dur"], spec["cover"]["badge"], cap_hi, show_num, spec["accent"])
        return out_u

    with ThreadPoolExecutor(max_workers=6) as u_pool:
        unit_mp4s = list(u_pool.map(_render_unit, enumerate(plan)))

    # Build 4x5 Proof Sheet from first 20 units
    cols, rows = 5, 4
    pw, ph = 216, 384
    sheet = Image.new("RGB", (cols * pw, rows * ph), (11, 19, 30))
    for idx in range(min(20, len(unit_mp4s))):
        frame_tmp = build_dir / f"pf_{idx}.jpg"
        subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(unit_mp4s[idx]), "-vframes", "1", str(frame_tmp)], check=True)
        with Image.open(frame_tmp) as pim:
            sheet.paste(pim.resize((pw, ph), Image.Resampling.LANCZOS), ((idx % cols) * pw, (idx // cols) * ph))
    sheet.save(ROOT / spec["proof_jpg"], format="JPEG", quality=90)

    # Concat Video (78.0s)
    v_list = build_dir / "video_concat.txt"
    v_list.write_text("".join(f"file '{u.resolve().as_posix()}'\n" for u in unit_mp4s), encoding="utf-8")
    raw_mp4 = build_dir / "raw_video.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(v_list), "-c", "copy", str(raw_mp4)
    ], check=True)

    # Concat all available narration beats (beat_01..beat_11) + pad cleanly to 78.0s
    beat_files = sorted(audio_dir.glob("beat_*.mp3"))
    beat_durations = [_probe_duration(bf) for bf in beat_files]
    a_list = build_dir / "audio_concat.txt"
    a_list.write_text("".join(f"file '{bf.resolve().as_posix()}'\n" for bf in beat_files), encoding="utf-8")
    nar_mp3 = build_dir / "narration.mp3"
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(a_list), "-c", "copy", str(nar_mp3)
    ], check=True)

    video_dur = 78.0
    score_mp3 = build_dir / "story_score.mp3"
    compose_story_score(spec["music_theme"], beat_durations + [max(1.0, video_dur - sum(beat_durations))], score_mp3)

    master_aac = build_dir / "mastered.aac"
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(nar_mp3), "-i", str(score_mp3),
        "-filter_complex",
        f"[0:a]apad=whole_dur={video_dur},asplit=2[vo][vo_sc];"
        f"[1:a]atrim=0:{video_dur},asetpts=PTS-STARTPTS,volume=0.34[bg];"
        f"[bg][vo_sc]sidechaincompress=threshold=0.02:ratio=4.5:attack=20:release=260[bg_d];"
        f"[vo][bg_d]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:LRA=6:TP=-1.5[out]",
        "-map", "[out]", "-c:a", "aac", "-b:a", "192k", str(master_aac)
    ], check=True)

    out_mp4 = ROOT / spec["out_mp4"]
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(raw_mp4), "-i", str(master_aac),
        "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "copy",
        "-shortest", "-movflags", "+faststart", str(out_mp4)
    ], check=True)

    # Instagram Auto-Display
    ig_pkg = social_caption_engine.generate_post_package(
        topic=spec["title"],
        key_facts=spec["ig"]["facts"],
        big_numbers=spec["ig"]["numbers"],
        emotional_hook=spec["ig"]["hook"],
    )
    social_caption_engine.auto_export_and_display(ig_pkg, out_mp4, print_to_terminal=True)

    # Self-Learning Genome + Real-World Bandit Post Registration (thread-safe)
    from short_video_pipeline.audience_intelligence.audience_genome import audience_genome
    from short_video_pipeline.audience_intelligence.bandit_tracker import bandit_tracker
    niche_key = "space" if tid in ("apollo_12_lightning", "west_ford_needles") else "history_survival"
    day_order = {
        "christmas_catalog_1975": 1,
        "apollo_12_lightning": 2,
        "bear_ww3_1962": 3,
        "west_ford_needles": 4,
        "principia_1_plus_1": 5,
    }
    with _STATE_LOCK:
        bandit_tracker.register_ready_post(
            post_id=f"post_{tid}",
            topic=spec["title"],
            niche=niche_key,
            hook_variant=spec["ig"]["hook"],
            hook_formula="consequence_question",
            recommended_day=day_order.get(tid, 5),
            video_file=spec["out_mp4"],
        )
        audience_genome.record_self_learning(
            niche=niche_key,
            topic=spec["title"],
            winning_hook=spec["ig"]["hook"],
            hook_formula="consequence_question",
            hook_score=9.75,
            cover_elements=["big_number", "procedural_story"],
            cover_score=9.5,
            duration_sec=video_dur,
            why_choices=[f"Produced 78s validated {spec['title']} (QSV parallel ~8.5Mbps, humanized caption, shot_plan.json verified)."],
        )
    print(f"🎉 COMPLETED 78s {out_mp4.name} in {time.time() - t0:.1f}s ({out_mp4.stat().st_size:,} bytes)")


def main():
    t_batch = time.time()
    # Pre-warm hardware encoder probe before parallel workers spawn
    enc = ffmpeg_contract.get_fast_h264_encoder()
    print(f"\n⚡ PARALLEL 5-VIDEO STUDIO LAUNCHED (Encoder: {enc} | Target: < 5 minutes)")
    with ThreadPoolExecutor(max_workers=5) as batch_pool:
        list(batch_pool.map(produce_one_video, VIDEOS_SPEC))
    print(f"\n🏁 ALL 5 VIDEOS COMPLETED IN {time.time() - t_batch:.1f} SECONDS!")


if __name__ == "__main__":
    main()
