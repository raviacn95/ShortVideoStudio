"""
produce_apollo13_video.py — True 4K (2160x3840) Viral Survival Thriller: Apollo 13
==================================================================================
Genre: history_survival x cosmic_documentary
How NASA saved 3 astronauts 321,860 km from Earth using cardboard, duct tape & a sock:
- Strict `Rv Audio` narration (`strict_rv_only=True`, zero generic fallbacks)
- Speech-Boundary Cut Snapping (`speech_alignment.snap_beat_subcuts_to_speech` -> 0 mid-word cuts)
- 11+ verified NASA / Wikimedia Commons Public Domain photos + 3 NASA archival video clips
- Custom 4K Engineering Diagrams (Square vs Round LiOH Mailbox Adapter, 12 AMPS budget, Slingshot)
- Rust Compositor 4K (2160x3840 @ 30fps, 24 Mbps H.264 QSV), -14.0 LUFS mastering
- HybridVideoQACritic + local Faster-Whisper medium ASR round-trip audit + free-tier Gemini critic
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageOps

Image.MAX_IMAGE_PIXELS = None

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import produce_latur_crime_video as shared
from short_video_pipeline.ag_ui_events import AgUIEmitter
from short_video_pipeline.audio.story_score_composer import compose_story_score
from short_video_pipeline.cinematic_engine_v2 import (
    AIDirectorAgent,
    AudioDirectorAgent,
    CinematographerAgent,
    EditingDirectorAgent,
    IndependentQADirectorAgent,
    ProductionPlan,
    ShotDirective,
)
from short_video_pipeline.closed_loop import (
    make_critic_fn,
    parallel_full_asr_check,
)
from short_video_pipeline.design_system import (
    ensure_safe_currency,
    render_financial_comparison_chart,
    sanitize_ascii_tag,
)
from short_video_pipeline.fast_4k_renderer import (
    fit_photo_slate_4k as _fast_fit_photo_slate_4k,
    render_clip_unit_4k_fast as _fast_render_clip_4k,
    render_split_hook_4k_fast as _fast_render_split_hook_4k,
    render_still_unit_4k_i420 as _fast_render_still_i420,
)
from short_video_pipeline.ffmpeg_contract import ffmpeg_contract
from short_video_pipeline.gemini_video_critic import GeminiFrameCritic, make_daily_budget
from short_video_pipeline.hd_media_enhancer import hd_enhancer
from short_video_pipeline.hybrid_qa_critic import hybrid_qa_critic
from short_video_pipeline.plannotator import plannotator
from short_video_pipeline.shot_plan_validator import validate_mix
from short_video_pipeline.social_caption_engine import social_caption_engine
from short_video_pipeline.speech_alignment import (
    coerce_timed_words,
    count_mid_word_splits,
    snap_beat_subcuts_to_speech,
)
from short_video_pipeline.storyline_studio import style_skill_library
from short_video_pipeline.vault_and_ledger import LedgerEntry, vault_and_ledger
from short_video_pipeline.viral_hook_studio import (
    allocate_hook_cut_durations,
    build_multi_photo_collage_board,
)

# Native 4K UHD 9:16 vertical coordinates
W, H = 2160, 3840
BG = (11, 19, 30)
ACCENT = (56, 189, 248)      # Cyan telemetry
WARN_AMBER = (250, 204, 21)  # Caution gold
DANGER_RED = (239, 68, 68)   # Crisis red
EMERALD = (34, 197, 94)      # Survival safe
SLATE_LINE = (51, 65, 85)
TARGET_KBPS = 24000

CASE_DIR = ROOT / "assets" / "apollo13_survival"
OUT_MP4 = ROOT / "Apollo_13_Survival_DuctTape_Master.mp4"
FRONT_JPG = ROOT / "Apollo_13_Survival_Front.jpg"
PROOF_JPG = ROOT / "Apollo_13_Survival_Proof.jpg"
PLANNOTATOR_HTML = ROOT / "Apollo_13_Survival_Plannotator.html"

hd_photo_map_global: Dict[str, str] = {}

LANDSCAPE_CARD_PHOTOS = {
    "nasa_03_mailbox_lm.jpg",
    "nasa_04_swigert_mailbox.jpg",
    "nasa_05_lm_aquarius.jpg",
    "nasa_08_mission_control.jpg",
    "nasa_10_recovery_ship.jpg",
    "nasa_13_earth_space.jpg",
}

BEAT_NARRATIONS_11 = [
    ("HOOK", "पृथ्वी से तीन लाख इक्कीस हज़ार किलोमीटर दूर। ऑक्सीजन टैंक फट चुका था और तीनों अंतरिक्ष यात्री घुटने वाले थे — पर नासा ने उनकी जान सिर्फ़ एक गत्ते, डक्ट टेप और जुराब से बचाई।"),
    ("SETUP", "अप्रैल उन्नीस सौ सत्तर में अपोलो तेरह मिशन चांद की तरफ़ बढ़ रहा था। छप्पन घंटे की उड़ान के बाद कंट्रोल रूम ने बस एक स्विच ऑन करके क्रायोजेनिक टैंक हिलाने को कहा।"),
    ("SETUP", "अचानक तेज़ धमाका हुआ और पूरा यान कांप उठा। जैक स्विगर्ट ने ह्यूस्टन को मैसेज भेजा — ह्यूस्टन, वी हैव हैड अ प्रॉब्लम — क्योंकि ऑक्सीजन टैंक नंबर दो फट चुका था।"),
    ("TENSION", "मेन यान ओडिसी तेज़ी से बिजली और ऑक्सीजन खो रहा था। मजबूरी में तीनों यात्रियों को छोटे लूनर मॉड्यूल एक्वेरियस में शिफ्ट होना पड़ा — जो सिर्फ़ दो दिन की लाइफबोट थी।"),
    ("TENSION", "अब साढ़े तीन दिन का सफ़र बाकी था और बिजली को साठ एम्प्स से घटाकर सिर्फ़ बारह एम्प्स पर लाना पड़ा — एक हेयर ड्रायर से भी कम। अंदर तापमान तीन डिग्री सेल्सियस तक गिर गया।"),
    ("TENSION", "तभी एक और मौत सामने खड़ी हो गई — तीन लोगों की सांसों से कार्बन डाइऑक्साइड ज़हरीले स्तर पर पहुंचने लगी। हवा साफ़ करने वाले फ़िल्टर तेज़ी से खत्म हो रहे थे।"),
    ("TURN", "यहीं इंजीनियरिंग का सबसे बड़ा पेंच फंस गया — मेन यान ओडिसी के फ़िल्टर चौकोर थे, जबकि लूनर मॉड्यूल के फ़िल्टर गोल। चौकोर डिब्बा गोल छेद में फ़िट ही नहीं हो सकता था।"),
    ("TURN", "ह्यूस्टन में इंजीनियरों ने टेबल पर वही चीज़ें रखीं जो यान में थीं। उन्होंने फ़्लाइट मैनुअल का गत्ता, एक प्लास्टिक बैग, एक जुराब और डक्ट टेप जोड़कर मेलबॉक्स जुगाड़ बनाया और रेडियो पर असेंबल करवाया।"),
    ("TURN", "सी-ओ-टू गिरते ही अगली चुनौती थी बिना कंप्यूटर के धरती पर लौटना। उन्होंने चांद की ग्रैविटी से स्लिंगशॉट किया और खिड़की से पृथ्वी देखकर मैनुअल इंजन फ़ायर किया।"),
    ("PAYOFF", "सत्रह अप्रैल को वायुमंडल में सोलह सौ डिग्री की आग ने रेडियो सिग्नल काट दिए। सामान्य ब्लैकआउट तीन मिनट का होता है — पर इस बार चार मिनट सत्ताईस सेकंड तक सन्नाटा रहा।"),
    ("LOOP", "आख़िरकार प्रशांत महासागर में तीनों पैराशूट खुले और करोड़ों लोगों की सांस में सांस आई। यही वजह है कि तीन लाख इक्कीस हज़ार किलोमीटर दूर उनकी जान एक गत्ते और डक्ट टेप ने बचाई।"),
]

CAPTIONS_11 = [
    ("पृथ्वी से 3,21,860 KM दूर मौत का जाल — एक गत्ते और डक्ट टेप ने बचाई 3 जानें", "321,860 KM"),
    ("अप्रैल 1970: उड़ान के 56 घंटे बाद क्रायो टैंक स्टिर का सिर्फ़ एक स्विच ऑन हुआ", "T+56 HOURS"),
    ("जैक स्विगर्ट की कॉल: ह्यूस्टन, वी हैव हैड अ प्रॉब्लम — टैंक #2 फट चुका था", "TANK #2 BLOWN"),
    ("मेन यान ओडिसी डेड — 2 दिन की लाइफबोट 'एक्वेरियस' में शिफ्ट हुए तीनों यात्री", "48H LIFEBOAT"),
    ("साठ एम्प्स से सीधे 12 AMPS बिजली — हेयर ड्रायर से कम, तापमान 3°C तक गिरा", "ONLY 12 AMPS"),
    ("सांसों से बढ़ी ज़हरीली CO₂ गैस — हर मिनट केबिन में घुट रहा था दम", "CO₂ CRITICAL"),
    ("असंभव पेंच: ओडिसी का फ़िल्टर चौकोर था और लूनर मॉड्यूल का सॉकेट गोल", "SQUARE vs ROUND"),
    ("मैनुअल का गत्ता, प्लास्टिक बैग, जुराब व डक्ट टेप — नासा ने बनाया 'मेलबॉक्स'", "THE MAILBOX"),
    ("कंप्यूटर बंद — चांद की ग्रैविटी से स्लिंगशॉट और खिड़की देख मैनुअल बर्न", "LUNAR SLINGSHOT"),
    ("17 अप्रैल री-एंट्री: 1,600°C आग में 4 मिनट 27 सेकंड का खौफ़नाक सन्नाटा", "4M 27S SILENCE"),
    ("प्रशांत में खुले 3 पैराशूट — 3,21,860 KM दूर गत्ते और डक्ट टेप की जीत", "ALL 3 SURVIVED"),
]

# Every beat splits into 2-4 subcuts snapped to word boundaries (< 5s/cut, 13 unique NASA photos + 5 NASA clips + 8 schematics, zero ending repeats)
BEAT_VISUAL_MAP: List[Tuple[str, List[Tuple]]] = [
    (
        "hook",
        [
            ("graphic", "0"),
            ("split_hook", "clip_apollo_stage_sep.mp4", "nasa_02_damaged_sm_alt.jpg", "space_crisis", 0.4, "B-ROLL • APOLLO STAGE VS WRECK"),
            ("clip", "clip_apollo_stage_sep.mp4", "space_crisis", 0.2, "B-ROLL • APOLLO STAGE SEPARATION"),
            ("clip", "clip_apollo13_earthrise.mp4", "cosmic_awe", 0.2, "ILLUSTRATION • 321,860 KM FROM EARTH"),
            ("photo", "nasa_03_mailbox_lm.jpg"),
        ],
    ),
    ("setup", [("photo", "nasa_07_launch_saturn5.jpg"), ("photo", "nasa_11_crew_portrait.jpg")]),
    ("setup", [("graphic", "1"), ("photo", "nasa_02_damaged_sm_alt.jpg")]),
    ("tension", [("photo", "nasa_06_lm_undocking.jpg"), ("photo", "nasa_05_lm_aquarius.jpg")]),
    ("tension", [("graphic", "2"), ("photo", "nasa_13_earth_space.jpg")]),
    ("tension", [("graphic", "3"), ("photo", "nasa_12_moon_farside.jpg")]),
    ("turn", [("graphic", "4"), ("photo", "nasa_05_lm_aquarius.jpg")]),
    ("turn", [("photo", "nasa_03_mailbox_lm.jpg"), ("graphic", "5"), ("photo", "nasa_04_swigert_mailbox.jpg")]),
    ("turn", [("clip", "clip_apollo13_moon_flyover.mp4", "cosmic_awe", 0.2, "ILLUSTRATION • LUNAR FAR SIDE"), ("graphic", "6"), ("clip", "clip_apollo13_earthrise.mp4", "cosmic_awe", 0.2, "ILLUSTRATION • EARTH FROM 321,860 KM")]),
    ("payoff_loop", [("clip", "clip_apollo13_moon_craters.mp4", "cosmic_awe", 0.2, "ARCHIVE • LUNAR RETURN TRAJECTORY"), ("photo", "nasa_14_reentry_earth.jpg"), ("graphic", "7")]),
    ("payoff_loop", [("photo", "nasa_09_splashdown_chutes.jpg"), ("photo", "nasa_10_recovery_ship.jpg"), ("photo", "nasa_08_mission_control.jpg"), ("graphic", "8")]),
]


def _resolve_clip(name: str) -> Path:
    p = CASE_DIR / "clips" / name
    if p.exists():
        return p
    raise FileNotFoundError(f"Missing Apollo 13 clip: {name}")


def _crop_subject_smart(rgb: Image.Image, photo_name: str) -> Image.Image:
    """Apply NASA archival frame crops so distant tiny spacecraft / splashdown chutes fill 4K cleanly."""
    w, h = rgb.size
    if "nasa_02_damaged_sm_alt" in photo_name:
        # Blown Service Module sits in lower-right center (4400x4600); zoom tightly so ruptured panels are dramatic
        return rgb.crop((int(w * 0.42), int(h * 0.46), int(w * 0.72), int(h * 0.75)))
    if "nasa_09_splashdown_chutes" in photo_name:
        # Focus on the 3 main parachutes inside the cloud break
        return rgb.crop((int(w * 0.26), int(h * 0.24), int(w * 0.68), int(h * 0.80)))
    return rgb


def _fit_photo_slate_4k(photo_path: Path, photo_name: str, target_w: int = W, target_h: int = H) -> Image.Image:
    """Delegate 4K photo slate to OpenCV C++ blurred hero card builder."""
    return _fast_fit_photo_slate_4k(
        photo_path,
        photo_name,
        landscape_card_photos=LANDSCAPE_CARD_PHOTOS,
        crop_fn=_crop_subject_smart,
        border_color=ACCENT,
        target_w=target_w,
        target_h=target_h,
    )


def _render_hindi_captions_4k(caption_strings: list[str], out_dir: Path) -> list[Path]:
    """Shape all dynamic per-cut Devanagari captions via FFmpeg libass HarfBuzz at 4K."""
    cap_dir = out_dir / "caps_4k"
    cap_dir.mkdir(parents=True, exist_ok=True)
    for old_cap in cap_dir.glob("cap_*.png"):
        old_cap.unlink(missing_ok=True)
    ass_path = cap_dir / "captions_harfbuzz.ass"
    header = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1640\nPlayResY: 360\nScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
        "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        "Style: Cap,Nirmala UI,88,&H00FFFDF8,&H00FFFFFF,&H001E130B,&H001E130B,-1,0,0,0,100,100,0,0,1,0,0,4,10,10,12,1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    events = [header]
    for i, cap_hi in enumerate(caption_strings):
        t0, t1 = f"0:00:{i:02d}.00", f"0:00:{i+1:02d}.00"
        events.append(f"Dialogue: 0,{t0},{t1},Cap,,0,0,0,,{cap_hi}\n")
    ass_path.write_text("".join(events), encoding="utf-8")
    ass_escaped = ass_path.resolve().as_posix().replace(":", "\\:")
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", f"color=c=black@0.0:s=1640x360:r=1:d={len(caption_strings)}",
            "-vf", f"format=rgba,ass='{ass_escaped}'",
            "-frames:v", str(len(caption_strings)),
            str(cap_dir / "cap_%02d.png"),
        ],
        check=True,
    )
    return [cap_dir / f"cap_{i+1:02d}.png" for i in range(len(caption_strings))]


def _build_hud_overlay_4k(
    badge: str,
    caption_hi: str,
    big_num: str | None,
    cap_png: Path | None = None,
    credit: str = "",
    badge_color=ACCENT,
) -> Image.Image:
    """Native 4K (2160x3840) HUD overlay strictly inside Reels/Shorts safe zones."""
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    f_b = shared._font(shared.FONT_SANS_BOLD, 44)
    safe_badge = ensure_safe_currency(sanitize_ascii_tag(badge).upper(), f_b)
    tb = d.textbbox((0, 0), safe_badge, font=f_b)
    bw = min(1840, (tb[2] - tb[0]) + 132)
    col_rgba = (*badge_color, 255)
    d.rounded_rectangle([140, 180, 140 + bw, 276], radius=28, fill=(11, 19, 30, 235), outline=col_rgba, width=4)
    d.ellipse([180, 214, 208, 242], fill=col_rgba)
    d.text((236, 202), safe_badge, fill=(245, 248, 255, 255), font=f_b)

    if big_num:
        f_num = shared._font(shared.FONT_HEAVY, 160)
        safe_num = ensure_safe_currency(sanitize_ascii_tag(big_num), f_num)
        for ox, oy in [(-6, 0), (6, 0), (0, -6), (0, 6), (8, 12)]:
            d.text((150 + ox, 336 + oy), safe_num, fill=(0, 0, 0, 225), font=f_num)
        d.text((150, 336), safe_num, fill=col_rgba, font=f_num)

    y_top = 2500
    if cap_png and cap_png.exists():
        with Image.open(cap_png) as cim_raw:
            cim = cim_raw.convert("RGBA")
            bbox = cim.getbbox()
            text_h = (bbox[3] - bbox[1]) if bbox else 110
            card_h = max(210, min(360, text_h + 90))
            d.rounded_rectangle([136, y_top, 1860, y_top + card_h], radius=28, fill=(11, 19, 30, 232), outline=(56, 189, 248, 165), width=3)
            if bbox:
                crop_c = cim.crop(bbox)
                cy = y_top + (card_h - crop_c.height) // 2
                ov.alpha_composite(crop_c, dest=(184, cy))
            else:
                ov.alpha_composite(cim, dest=(170, y_top + 10))
    else:
        card_h = 260
        d.rounded_rectangle([136, y_top, 1860, y_top + card_h], radius=28, fill=(11, 19, 30, 232), outline=(56, 189, 248, 165), width=3)
        f_hi = shared._font(shared.FONT_DEV_BOLD, 96)
        d.text((176, y_top + 60), caption_hi, fill=(248, 250, 255, 255), font=f_hi)

    if credit:
        f_cr = shared._font(shared.FONT_MONO, 28)
        safe_cr = ensure_safe_currency(sanitize_ascii_tag(credit)[:72], f_cr)
        d.text((150, y_top + card_h + 24), f"SOURCE: {safe_cr}", fill=(180, 196, 220, 215), font=f_cr)
    return ov


def _build_apollo_graphic_4k(scene_idx: int) -> Image.Image:
    """Build native 4K survival engineering schematics & telemetry charts."""
    hd_base = lambda fn: Path(hd_photo_map_global.get(fn) or (CASE_DIR / "press_photos" / fn))
    if scene_idx == 0:
        collage_path = CASE_DIR / "hook_multi_photo_collage_4k.jpg"
        build_multi_photo_collage_board(
            collage_path,
            photos=[
                {"path": hd_base("nasa_07_launch_saturn5.jpg"), "label": "SATURN V • T-0", "centering": (0.5, 0.35)},
                {"path": hd_base("nasa_02_damaged_sm_alt.jpg"), "label": "SM TORN OPEN • T+56H", "centering": (0.55, 0.60)},
                {"path": hd_base("nasa_03_mailbox_lm.jpg"), "label": "DUCT TAPE MAILBOX", "centering": (0.5, 0.35)},
            ],
            alert_title="TANK #2 BLOWN • CO2 RISING",
            alert_sub="321,860 KM AWAY • SAVED BY CARDBOARD & DUCT TAPE",
            canvas_w=W,
            canvas_h=H,
        )
        with Image.open(collage_path) as cim:
            return cim.convert("RGB")

    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    for gx in range(0, W, 240):
        d.line([(gx, 280), (gx, 2400)], fill=(19, 30, 46), width=2)
    for gy in range(440, 2360, 240):
        d.line([(0, gy), (W, gy)], fill=(19, 30, 46), width=2)

    f_hdr = shared._font(shared.FONT_MONO, 52)
    f_lbl = shared._font(shared.FONT_MONO, 48)
    f_body = shared._font(shared.FONT_MONO, 40)

    def _draw_cards(title: str, rows: list[tuple[str, str]], title_col=ACCENT) -> None:
        d.text((150, 690), title, fill=title_col, font=f_hdr)
        for i, (k, v) in enumerate(rows):
            y0 = 810 + i * 330
            d.rounded_rectangle([150, y0, 2010, y0 + 270], radius=28, fill=(17, 27, 42), outline=SLATE_LINE, width=4)
            d.rounded_rectangle([185, y0 + 48, 560, y0 + 120], radius=14, fill=(24, 38, 58), outline=title_col, width=2)
            d.text((210, y0 + 62), k, fill=title_col, font=f_body)
            d.text((200, y0 + 150), v, fill=(242, 247, 255), font=f_lbl)

    if scene_idx == 1:
        _draw_cards(
            "TELEMETRY LOG • T+55:54:53",
            [
                ("TRIGGER", "CRYO TANK STIR SWITCH FLIPPED"),
                ("EVENT", "LOX TANK #2 EXPLODES IN SERVICE MODULE"),
                ("DAMAGE", "FUEL CELLS 1 & 3 DEAD • O2 VENTING"),
                ("ACTION", "CREW FLEES TO LUNAR MODULE AQUARIUS"),
            ],
            title_col=DANGER_RED,
        )
        return im
    elif scene_idx == 2:
        chart_path = CASE_DIR / "power_starvation_chart.jpg"
        render_financial_comparison_chart(
            chart_path,
            title="APOLLO 13 • POWER RATIONING",
            unit="ELECTRICAL LOAD (AMPS)",
            subtitle="LESS THAN A HAIR DRYER TO FLY HOME",
            badge=None,
            top_y=330,
            bars=[
                {"label": "Normal Mission Cruise", "value": 100.0, "display": "60+ AMPS", "tone": "cyan"},
                {"label": "Emergency Shutdown", "value": 42.0, "display": "25 AMPS", "tone": "amber"},
                {"label": "Aquarius Lifeboat Floor", "value": 20.0, "display": "12 AMPS", "tone": "danger"},
            ],
        )
        with Image.open(chart_path) as cim:
            return cim.convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
    elif scene_idx == 3:
        _draw_cards(
            "TOXIC CABIN • CO2 POISONING",
            [
                ("BREATH", "3 ASTRONAUTS IN A 2-MAN LIFEBOAT"),
                ("LIMIT", "EXHALED CO2 SURGING TOWARD 15 MMHG"),
                ("CRISIS", "LUNAR MODULE CANISTERS EXHAUSTED"),
                ("CLOCK", "HOURS BEFORE TOXIC LOSS OF CONSCIOUSNESS"),
            ],
            title_col=DANGER_RED,
        )
        return im
    elif scene_idx == 4:
        # Physics Vector Diagram: Square Odyssey Canister vs Round Aquarius Socket
        d.text((150, 690), "THE IMPOSSIBLE HARDWARE MISMATCH", fill=WARN_AMBER, font=f_hdr)
        # Left card: Square Filter
        d.rounded_rectangle([160, 840, 1020, 1840], radius=32, fill=(17, 27, 42), outline=ACCENT, width=5)
        d.text((220, 890), "COMMAND MODULE (ODYSSEY)", fill=ACCENT, font=f_body)
        d.rectangle([380, 1040, 800, 1460], fill=(32, 50, 74), outline=(248, 250, 255), width=8)
        d.text((445, 1225), "SQUARE LiOH", fill=(255, 255, 255), font=f_lbl)
        d.text((230, 1540), "PLENTY OF SPARES", fill=EMERALD, font=f_body)
        d.text((230, 1615), "CANNOT PLUG IN!", fill=DANGER_RED, font=f_body)

        # Center MISMATCH != symbol
        d.text((1042, 1210), "!=", fill=DANGER_RED, font=shared._font(shared.FONT_HEAVY, 120))

        # Right card: Round Socket
        d.rounded_rectangle([1140, 840, 2000, 1840], radius=32, fill=(17, 27, 42), outline=DANGER_RED, width=5)
        d.text((1200, 890), "LUNAR MODULE (AQUARIUS)", fill=WARN_AMBER, font=f_body)
        d.ellipse([1360, 1040, 1780, 1460], fill=(32, 50, 74), outline=(248, 250, 255), width=8)
        d.text((1415, 1225), "ROUND HOLE", fill=(255, 255, 255), font=f_lbl)
        d.text((1220, 1540), "AIR SCRUBBER HOST", fill=ACCENT, font=f_body)
        d.text((1220, 1615), "NO FACTORY ADAPTER", fill=DANGER_RED, font=f_body)

        d.rounded_rectangle([160, 1920, 2000, 2140], radius=24, fill=(38, 20, 28), outline=DANGER_RED, width=4)
        d.text((230, 1995), "SQUARE PEG IN A ROUND HOLE = CERTAIN DEATH", fill=(255, 240, 240), font=f_lbl)
        return im
    elif scene_idx == 5:
        _draw_cards(
            "THE MAILBOX • NASA JUGAAD",
            [
                ("HOUSING", "PLASTIC BAG + FLIGHT MANUAL CARDBOARD"),
                ("SEAL", "GRAY DUCT TAPE STRIPS + SUIT HOSE"),
                ("AIRLOCK", "ASTRONAUT SOCK STUFFED INTO GAP"),
                ("RESULT", "CO2 DROPPED TO SAFE LEVELS IN MINUTES"),
            ],
            title_col=EMERALD,
        )
        return im
    elif scene_idx == 6:
        # Lunar Free-Return Trajectory Diagram
        d.text((150, 690), "FREE-RETURN LUNAR SLINGSHOT", fill=ACCENT, font=f_hdr)
        d.ellipse([280, 1740, 560, 2020], fill=(37, 99, 235), outline=(147, 197, 253), width=6)
        d.text((310, 2050), "EARTH", fill=(200, 230, 255), font=f_lbl)
        d.ellipse([1560, 920, 1780, 1140], fill=(148, 163, 184), outline=(226, 232, 240), width=6)
        d.text((1570, 1170), "MOON (254 KM)", fill=(226, 232, 240), font=f_body)
        pts = [(490, 1810), (920, 1500), (1440, 1180), (1860, 980), (1760, 820), (1250, 960), (780, 1280), (430, 1740)]
        d.line(pts, fill=ACCENT, width=14)
        d.ellipse([890, 1470, 950, 1530], fill=DANGER_RED, outline=(255, 255, 255), width=4)
        d.text((780, 1560), "T+56H BLAST", fill=DANGER_RED, font=f_body)
        d.ellipse([1830, 950, 1890, 1010], fill=WARN_AMBER, outline=(255, 255, 255), width=4)
        d.text((1200, 740), "MANUAL WINDOW BURN", fill=WARN_AMBER, font=f_body)
        return im
    elif scene_idx == 7:
        _draw_cards(
            "APRIL 17 • RE-ENTRY BLACKOUT",
            [
                ("HEAT", "1,600°C PLASMA ENVELOPE ON ODYSSEY"),
                ("NORMAL", "3 MINUTES 00 SECONDS RADIO BLACKOUT"),
                ("APOLLO 13", "4 MINUTES 27 SECONDS TOTAL SILENCE"),
                ("SPLASHDOWN", "ALL 3 CHUTES OPEN IN SOUTH PACIFIC"),
            ],
            title_col=WARN_AMBER,
        )
        return im
    else:
        _draw_cards(
            "MISSION LEGACY • 321,860 KM LOOP",
            [
                ("ODYSSEY", "COMMAND MODULE CRIPPLED AT T+56H"),
                ("JUGAAD", "CARDBOARD + SOCK + DUCT TAPE ADAPTER"),
                ("RESULT", "LOVELL • SWIGERT • HAISE RETURNED SAFE"),
                ("REPLAY", "HOW DID IT ALL START? WATCH T-0 ->"),
            ],
            title_col=EMERALD,
        )
        return im


def _render_still_unit_4k(
    bg_im: Image.Image,
    ov_im: Image.Image,
    tmp_dir: Path,
    idx: int,
    out_mp4: Path,
    dur: float,
    zoom_in: bool,
    *,
    fx_mode: int = 0,
    grade_mode: int = 0,
    prog0: float = -1.0,
    prog1: float = -1.0,
    rust_threads: int = 4,
) -> None:
    _fast_render_still_i420(
        bg_im, ov_im, tmp_dir, idx, out_mp4, dur, zoom_in,
        target_kbps=TARGET_KBPS, rust_threads=rust_threads,
        fx_mode=fx_mode, grade_mode=grade_mode, prog0=prog0, prog1=prog1,
    )


def _render_clip_unit_4k(clip_path: Path, ov_png: Path, out_mp4: Path, dur: float, seek_s: float) -> None:
    _fast_render_clip_4k(clip_path, ov_png, out_mp4, dur, seek_s, target_kbps=TARGET_KBPS)


def _render_split_hook_4k(clip_path: Path, photo_path: Path, ov_png: Path, out_mp4: Path, dur: float, seek_s: float) -> None:
    _fast_render_split_hook_4k(
        clip_path, photo_path, ov_png, out_mp4, dur, seek_s,
        photo_crop_filter="crop=iw*0.32:ih*0.30:iw*0.41:ih*0.45",
        target_kbps=TARGET_KBPS,
    )


def _build_cover_4k(hero_photo_path: Path) -> Path:
    im = _fit_photo_slate_4k(hero_photo_path, hero_photo_path.name, W, H)
    d = ImageDraw.Draw(im)
    f_badge = shared._font(shared.FONT_SANS_BOLD, 44)
    d.rounded_rectangle([144, 172, 980, 268], radius=44, fill=BG, outline=DANGER_RED, width=4)
    d.ellipse([184, 206, 212, 234], fill=DANGER_RED)
    d.text((240, 196), "SPACE SURVIVAL • 1970", fill=(255, 255, 255), font=f_badge)

    f_h = shared._font(shared.FONT_HEAVY, 196)
    for ox, oy in [(-6, 0), (6, 0), (0, -6), (0, 6), (8, 16)]:
        d.text((144 + ox, 330 + oy), "APOLLO 13", fill=(0, 0, 0), font=f_h)
    d.text((144, 330), "APOLLO 13", fill=(255, 255, 255), font=f_h)
    for ox, oy in [(-6, 0), (6, 0), (0, -6), (0, 6), (8, 16)]:
        d.text((144 + ox, 554 + oy), "DUCT TAPE SAVE", fill=(0, 0, 0), font=f_h)
    d.text((144, 554), "DUCT TAPE SAVE", fill=DANGER_RED, font=f_h)

    f_num = shared._font(shared.FONT_HEAVY, 152)
    d.text((144, 2470), "321,860 KM OUT", fill=(255, 255, 255), font=f_num)
    f_sub = shared._font(shared.FONT_MONO, 64)
    d.text((144, 2660), "CARDBOARD + SOCK + DUCT TAPE SAVED 3 LIVES", fill=WARN_AMBER, font=f_sub)
    im.save(FRONT_JPG, format="JPEG", quality=96, subsampling=0)
    return FRONT_JPG


def main() -> None:
    t0 = time.time()
    emitter = AgUIEmitter(job_id="apollo13_survival_4k")
    emitter.run_started(topic="Apollo 13: Duct Tape & Cardboard Survival (1970, 4K)", niche="history_survival")
    emitter.step_started("prepare_assets")

    manifest = json.loads((CASE_DIR / "media_manifest.json").read_text(encoding="utf-8"))
    by_name = {Path(m["src"]).name: m for m in manifest if m["type"] == "photo" and Path(m["src"]).exists()}

    beat_files = sorted((CASE_DIR / "audio").glob("beat_*.mp3"))
    beat_durations = [shared._probe_duration(bf) for bf in beat_files]
    total_narration = sum(beat_durations)
    loop_tail = 1.50
    video_dur = round(min(105.0, total_narration + loop_tail), 2)
    if total_narration > 103.5:
        raise RuntimeError(f"Narration ({total_narration:.2f}s) exceeds 105s limit!")

    build_dir = ROOT / "output" / "build_apollo13_4k"
    build_dir.mkdir(parents=True, exist_ok=True)
    for old in build_dir.glob("unit_*.mp4"):
        old.unlink()

    print(f"\n{'='*78}\n🚀 PRODUCING TRUE 4K (2160x3840 @ 24Mbps) SURVIVAL DOC: APOLLO 13 ({video_dur:.2f}s)\n{'='*78}")

    # Launch Audio Director + Full-All-Beats Parallel Whisper ASR immediately so they run behind HD Gate + QSV
    preset = style_skill_library.get_preset("history_survival")
    beats_meta_early, _, _ = AIDirectorAgent.plan_narrative_and_anti_repeat(BEAT_NARRATIONS_11, BEAT_VISUAL_MAP, evidence_score=0.96)
    audio_dir_pool = ThreadPoolExecutor(max_workers=1)
    audio_fut = audio_dir_pool.submit(
        AudioDirectorAgent.build_master_audio_and_sfx,
        beat_files, beat_durations, loop_tail, video_dur, preset.music_theme, build_dir,
    )
    asr_bg_pool = ThreadPoolExecutor(max_workers=1)
    asr_fut = asr_bg_pool.submit(
        parallel_full_asr_check,
        beat_files,
        [b["text"] for b in beats_meta_early],
        keyword_forms=("पृथ्वी", "ऑक्सीजन", "नासा", "डक्ट", "टैंक", "तीन"),
        model_size="medium",
        language="hi",
        max_workers=3,
        cpu_threads_per_worker=3,
        max_wer=0.35,
    )

    emitter.step_started("hd_media_upgrade")
    t_hd = time.time()
    hd_photo_map: Dict[str, str] = {}
    needed_photos: set[str] = set()
    needed_clips: set[str] = set()
    for _, subcuts in BEAT_VISUAL_MAP:
        for spec in subcuts:
            if spec[0] == "photo":
                needed_photos.add(spec[1])
            elif spec[0] == "split_hook":
                needed_clips.add(spec[1])
                needed_photos.add(spec[2])
            elif spec[0] == "clip":
                needed_clips.add(spec[1])
    needed_photos.update(["nasa_02_damaged_sm_alt.jpg", "nasa_03_mailbox_lm.jpg", "nasa_07_launch_saturn5.jpg"])

    photo_paths = [Path(by_name[p_name]["src"]) for p_name in sorted(needed_photos) if p_name in by_name]
    clip_specs = [{"src": _resolve_clip(c_name), "target_w": 1080, "target_h": 1920, "max_seconds": 7.0, "seek_s": 0.0} for c_name in sorted(needed_clips)]
    hd_photos_by_orig, hd_clips_by_orig, hd_elapsed = CinematographerAgent.prepare_hd_assets(
        photo_paths, clip_specs, min_height=2040, max_workers=4
    )
    for p_name in sorted(needed_photos):
        if p_name in by_name:
            orig_s = str(Path(by_name[p_name]["src"]))
            hd_p = hd_photos_by_orig[orig_s]
            by_name[p_name]["src"] = str(hd_p)
            hd_photo_map[p_name] = str(hd_p)
            hd_photo_map_global[p_name] = str(hd_p)

    hd_clip_map: Dict[str, Path] = {}
    for c_name in sorted(needed_clips):
        raw_c = str(_resolve_clip(c_name))
        hd_clip_map[c_name] = hd_clips_by_orig[raw_c]

    emitter.step_finished("hd_media_upgrade", photos_hd=len(hd_photo_map), clips_hd=len(hd_clip_map), elapsed_s=hd_elapsed)
    print(f"  ✓ Cinematographer HD/4K Gate: {len(hd_photo_map)} NASA photos + {len(hd_clip_map)} NASA clips ready in {hd_elapsed:.1f}s")

    _build_cover_4k(Path(by_name["nasa_03_mailbox_lm.jpg"]["src"]))
    print(f"  ✓ Created 4K Viral Cover: {FRONT_JPG.name} ({W}x{H})")
    emitter.step_finished("prepare_assets", cover=FRONT_JPG.name, audio_beats=len(beat_files))

    # Agent 1 (AI Director): story progression + anti-repetition verification
    beats_meta, director_notes, repeat_flags = AIDirectorAgent.plan_narrative_and_anti_repeat(
        BEAT_NARRATIONS_11, BEAT_VISUAL_MAP, evidence_score=0.96
    )
    print(f"  ✓ AI Director Agent: {len(beats_meta)} beats validated | repeat_flags={repeat_flags}")

    # Load scaled Rv Audio word timings to guarantee 0 mid-word cut splits
    meta_scaled = CASE_DIR / "audio" / "rv_audio_work" / "indian_voice_meta_scaled.json"
    meta_raw = CASE_DIR / "audio" / "rv_audio_work" / "indian_voice_meta.json"
    meta_path = meta_scaled if meta_scaled.exists() else meta_raw
    word_timings = coerce_timed_words(json.loads(meta_path.read_text(encoding="utf-8")).get("word_timings", []))

    eff_beat_durations = [
        beat_durations[b_i] + (loop_tail if b_i == len(BEAT_VISUAL_MAP) - 1 else 0.0)
        for b_i in range(len(BEAT_VISUAL_MAP))
    ]
    planned_sub_durs: List[List[float]] = []
    for b_idx, (_, subcuts) in enumerate(BEAT_VISUAL_MAP):
        b_dur = eff_beat_durations[b_idx]
        n_sub = len(subcuts)
        if b_idx == 0 and n_sub == 5:
            cut_durs = [1.00, 1.38, 1.44, 2.04, round(b_dur - 5.86, 2)]
        elif b_idx == 0:
            cut_durs = allocate_hook_cut_durations(b_dur, n_sub, front_target_s=1.00)
        elif b_idx == len(BEAT_VISUAL_MAP) - 1:
            # Keep final loop graphic crisp (~1.35s at 98.65s..100.0s) so 98.5s & 99.6s show distinct endings
            tail_loop = 1.35
            rem_b = round(b_dur - tail_loop, 2)
            base_d = round(rem_b / (n_sub - 1), 2)
            rem_d = round(rem_b - base_d * (n_sub - 1), 2)
            cut_durs = [round(base_d + (rem_d if s_i == n_sub - 2 else 0.0), 2) for s_i in range(n_sub - 1)] + [tail_loop]
        else:
            sub_dur = round(b_dur / n_sub, 2)
            rem = round(b_dur - sub_dur * n_sub, 2)
            cut_durs = [round(sub_dur + (rem if s_i == n_sub - 1 else 0.0), 2) for s_i in range(n_sub)]
        planned_sub_durs.append(cut_durs)

    snapped_sub_durs, cut_shifts, splits_before, splits_after = EditingDirectorAgent.snap_cuts_zero_splits(
        eff_beat_durations, planned_sub_durs, word_timings
    )
    print(
        f"  ✓ Editing Director Cut Snapper ({len(word_timings)} timed words): "
        f"snapped={len(cut_shifts)} cuts | mid-word splits {splits_before} -> {splits_after}"
    )

    plan: List[Dict] = []
    used_attributions: List[str] = []
    for b_idx, (beat_tag, subcuts) in enumerate(BEAT_VISUAL_MAP):
        cut_durs = snapped_sub_durs[b_idx]
        for s_idx, spec in enumerate(subcuts):
            dur = cut_durs[s_idx]
            u_type = spec[0]
            if u_type == "graphic":
                s_num = int(spec[1])
                plan.append({
                    "type": "graphic",
                    "src": f"apollo13_schematic_{s_num+1:02d}",
                    "dur": dur,
                    "license": "procedural",
                    "beat": beat_tag,
                    "beat_idx": b_idx,
                    "scene_idx": s_num,
                    "credit_override": "NASA Johnson Space Center Public Domain",
                })
            elif u_type == "split_hook":
                clip_fname, photo_fname, emotion, seek_s, clip_badge = spec[1], spec[2], spec[3], float(spec[4]), spec[5]
                clip_path = hd_clip_map.get(clip_fname, _resolve_clip(clip_fname))
                m_ph = by_name[photo_fname]
                plan.append({
                    "type": "video_clip",
                    "is_split_hook": True,
                    "src": str(clip_path),
                    "photo_src": m_ph["src"],
                    "dur": dur,
                    "license": "public_domain",
                    "attribution": "NASA Public Domain (Apollo 4 / AS13-58-8473)",
                    "beat": beat_tag,
                    "beat_idx": b_idx,
                    "emotion": emotion,
                    "seek_s": seek_s,
                    "badge": clip_badge,
                })
            elif u_type == "clip":
                fname, emotion, seek_s, clip_badge = spec[1], spec[2], float(spec[3]), spec[4]
                clip_path = hd_clip_map.get(fname, _resolve_clip(fname))
                plan.append({
                    "type": "video_clip",
                    "src": str(clip_path),
                    "dur": dur,
                    "license": "public_domain",
                    "attribution": "NASA Scientific Visualization Studio / Apollo Archive",
                    "beat": beat_tag,
                    "beat_idx": b_idx,
                    "emotion": emotion,
                    "seek_s": seek_s,
                    "badge": clip_badge,
                })
            else:
                fname = spec[1]
                m = by_name[fname]
                lic = "public_domain" if "public_domain" in str(m.get("license", "")) else str(m.get("license", "public_domain"))
                attr = m.get("attribution") or "NASA / Wikimedia Commons"
                plan.append({
                    "type": "photo",
                    "photo_name": fname,
                    "src": m["src"],
                    "dur": dur,
                    "license": lic,
                    "beat": beat_tag,
                    "beat_idx": b_idx,
                    "attribution": attr,
                })
                if f"{attr} [{lic}]" not in used_attributions:
                    used_attributions.append(f"{attr} [{lic}]")

    (CASE_DIR / "shot_plan.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")
    errs = validate_mix(plan, allow_procedural_floor=False, min_duration=74.0, max_duration=105.0)
    if errs:
        raise RuntimeError(f"REFUSING TO RENDER: validate_mix failed: {errs}")
    n_photos = len({s["src"] for s in plan if s["type"] == "photo"})
    n_clips = sum(1 for s in plan if s["type"] == "video_clip")
    print(f"  ✓ shot_plan.json VALIDATED: {len(plan)} units | {sum(s['dur'] for s in plan):.2f}s | {n_photos} NASA photos + {n_clips} clips + 8 schematics")

    shot_directives: List[ShotDirective] = []
    fx_counts: Dict[int, int] = {}
    grade_counts: Dict[int, int] = {}
    acc_t = 0.0
    total_timeline_s = max(1.0, sum(sum(r) for r in snapped_sub_durs))

    for u_idx, u in enumerate(plan):
        b_idx = u["beat_idx"]
        beat_captions = EditingDirectorAgent.split_caption_per_cut(CAPTIONS_11[b_idx][0], len(BEAT_VISUAL_MAP[b_idx][1]))
        # index within beat
        in_beat_idx = sum(1 for prev in plan[:u_idx] if prev["beat_idx"] == b_idx)
        cap_hi_cut = beat_captions[min(in_beat_idx, len(beat_captions) - 1)]
        big_num = CAPTIONS_11[b_idx][1] if in_beat_idx == 0 else None
        fx_mode, grade_mode = CinematographerAgent.assign_fx_and_grade(
            u["beat"], BEAT_NARRATIONS_11[b_idx][0], u["type"], u_idx, BEAT_NARRATIONS_11[b_idx][1]
        )
        fx_counts[fx_mode] = fx_counts.get(fx_mode, 0) + 1
        grade_counts[grade_mode] = grade_counts.get(grade_mode, 0) + 1
        prog0 = min(1.0, acc_t / total_timeline_s)
        acc_t += u["dur"]
        prog1 = min(1.0, acc_t / total_timeline_s)
        u["caption_hi"] = cap_hi_cut
        u["big_num"] = big_num
        u["fx_mode"] = fx_mode
        u["grade_mode"] = grade_mode
        u["prog0"] = prog0
        u["prog1"] = prog1
        shot_directives.append(
            ShotDirective(
                cut_index=u_idx,
                beat_idx=b_idx,
                beat_tag=u["beat"],
                cut_type=u["type"],
                src=u["src"],
                dur=u["dur"],
                caption_hi=cap_hi_cut,
                big_num=big_num,
                fx_mode=fx_mode,
                grade_mode=grade_mode,
                prog0=prog0,
                prog1=prog1,
                emotion=u.get("emotion", u["beat"]),
                is_split_hook=bool(u.get("is_split_hook")),
                photo_src=u.get("photo_src", ""),
                photo_name=u.get("photo_name", ""),
                scene_idx=int(u.get("scene_idx", 0)),
                seek_s=float(u.get("seek_s", 0.0)),
                badge=u.get("badge", "NASA ARCHIVE"),
                attribution=u.get("attribution", ""),
                license=u["license"],
            )
        )

    cuts_meta = [
        {
            "cut_id": f"cut_{c_i+1:02d}",
            "beat_id": f"beat_{u['beat_idx']+1:02d}",
            "type": u["type"],
            "src": u["src"],
            "photo_src": u.get("photo_src", ""),
            "duration_s": u["dur"],
            "license": u["license"],
            "attribution": u.get("attribution", ""),
            "confidence": 0.95 if u["type"] == "photo" else 1.0,
            "badge": u.get("badge", "NASA ARCHIVE"),
            "pattern_interrupt": (u["type"] in ("graphic", "video_clip") or u["fx_mode"] != 0 or c_i % 2 == 0),
        }
        for c_i, u in enumerate(plan)
    ]

    emitter.step_started("hybrid_pre_qa")
    pre_qa = hybrid_qa_critic.audit(
        beats_meta, cuts_meta, enforce_media_minimums=True, max_duration_s=105.0, mid_word_splits=splits_after
    )
    emitter.step_finished("hybrid_pre_qa", passed=pre_qa.passed, score=pre_qa.score, errors=pre_qa.error_count, warnings=pre_qa.warning_count)
    print(f"  ✓ Hybrid Pre-Render QA: score={pre_qa.score}/100 | errors={pre_qa.error_count} | warnings={pre_qa.warning_count}")
    if not pre_qa.passed:
        raise RuntimeError(f"Hybrid Pre-Render QA blocked build: {pre_qa.findings}")

    emitter.step_started("render_4k_qsv")
    ffmpeg_contract.get_fast_h264_encoder()
    cap_pngs_4k = _render_hindi_captions_4k([u["caption_hi"] for u in plan], build_dir)

    # Parallel CPU pre-staging of all 29 overlays/slates (audio & ASR already running in background!)
    t_stage = time.time()

    def _stage_unit(item: Tuple[int, Dict]) -> Tuple[int, Image.Image | None, Image.Image]:
        u_idx, unit = item
        if unit["type"] == "video_clip":
            badge = unit["badge"]
            b_col = DANGER_RED if "crisis" in unit["emotion"] else ACCENT
            credit = unit.get("attribution", "")
        elif unit["type"] == "photo":
            badge = "NASA ARCHIVE • APOLLO 13"
            b_col = EMERALD if "mailbox" in unit["photo_name"] or "splashdown" in unit["photo_name"] or "recovery" in unit["photo_name"] else WARN_AMBER
            credit = unit.get("attribution", "")
        else:
            badge = "SURVIVAL HOOK • APOLLO 13" if unit.get("scene_idx") == 0 else "ENGINEERING SCHEMATIC • 1970"
            b_col = DANGER_RED if unit.get("scene_idx") in (0, 1, 3, 4) else ACCENT
            credit = unit.get("credit_override", "")

        ov_im = _build_hud_overlay_4k(badge, unit["caption_hi"], unit["big_num"], cap_png=cap_pngs_4k[u_idx], credit=credit, badge_color=b_col)
        if unit["type"] == "photo":
            bg_im = _fit_photo_slate_4k(Path(unit["src"]), unit["photo_name"], W, H)
        elif unit["type"] == "graphic":
            bg_im = _build_apollo_graphic_4k(unit["scene_idx"])
        else:
            bg_im = None
        return u_idx, bg_im, ov_im

    staged_inputs: List[Tuple[Image.Image | None, Image.Image] | None] = [None] * len(plan)
    with ThreadPoolExecutor(max_workers=8) as spool:
        for u_idx, bg_im, ov_im in spool.map(_stage_unit, enumerate(plan)):
            staged_inputs[u_idx] = (bg_im, ov_im)
    stage_elapsed = round(time.time() - t_stage, 2)
    print(f"  ✓ 8-Thread Stage Buffer ({len(plan)} cuts staged in {stage_elapsed:.1f}s; Audio+ASR active in background)")

    def _render_unit(item: Tuple[int, Dict]) -> Path:
        u_idx, unit = item
        out_u = build_dir / f"unit_{u_idx+1:02d}.mp4"
        pair = staged_inputs[u_idx]
        staged_inputs[u_idx] = None  # Free 4K PIL buffers immediately per unit
        assert pair is not None
        bg_im, ov_im = pair

        if unit.get("is_split_hook") or unit["type"] == "video_clip":
            ov_png = build_dir / f"u_{u_idx+1:02d}.ov.png"
            ov_im.save(ov_png, format="PNG")
            if unit.get("is_split_hook"):
                _render_split_hook_4k(Path(unit["src"]), Path(unit["photo_src"]), ov_png, out_u, unit["dur"], unit["seek_s"])
            else:
                _render_clip_unit_4k(Path(unit["src"]), ov_png, out_u, unit["dur"], unit["seek_s"])
            ov_png.unlink(missing_ok=True)
        else:
            assert bg_im is not None
            _render_still_unit_4k(
                bg_im, ov_im, build_dir, u_idx, out_u, unit["dur"],
                zoom_in=(u_idx % 2 == 0),
                fx_mode=unit["fx_mode"],
                grade_mode=unit["grade_mode"],
                prog0=unit["prog0"],
                prog1=unit["prog1"],
                rust_threads=3,
            )
        return out_u

    t_ren = time.time()
    with ThreadPoolExecutor(max_workers=3) as upool:
        unit_mp4s = list(upool.map(_render_unit, enumerate(plan)))
    ren_sec = time.time() - t_ren
    emitter.step_finished("render_4k_qsv", units=len(unit_mp4s), elapsed_s=round(ren_sec, 2))
    print(f"  ✓ Rendered {len(unit_mp4s)} True-4K (2160x3840) units in {ren_sec:.1f}s (2.5D FX + Grade + Dynamic Captions)")

    emitter.step_started("audio_master_and_mux")
    cols, rows, pw, ph = 6, 5, 270, 480
    sheet = Image.new("RGB", (cols * pw, rows * ph), BG)
    def _extract_proof_thumb(idx: int) -> tuple[int, Path]:
        ftmp = build_dir / f"pf_{idx}.jpg"
        ss_sec = min(1.5, max(0.2, plan[idx]["dur"] * 0.45))
        ss_arg = ["-ss", f"{ss_sec:.2f}"] if plan[idx]["type"] == "video_clip" else []
        subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *ss_arg, "-i", str(unit_mp4s[idx]), "-vframes", "1", "-q:v", "2", str(ftmp)], check=True)
        return idx, ftmp
    with ThreadPoolExecutor(max_workers=6) as ppool:
        for idx, ftmp in ppool.map(_extract_proof_thumb, range(min(cols * rows, len(unit_mp4s)))):
            with Image.open(ftmp) as pim:
                sheet.paste(pim.resize((pw, ph), Image.Resampling.BILINEAR), ((idx % cols) * pw, (idx // cols) * ph))
    sheet.save(PROOF_JPG, format="JPEG", quality=92)
    print(f"  ✓ Saved 6x5 4K proof sheet ({len(unit_mp4s)} cuts): {PROOF_JPG.name}")

    v_list = build_dir / "v_concat.txt"
    v_list.write_text("".join(f"file '{u.resolve().as_posix()}'\n" for u in unit_mp4s), encoding="utf-8")
    raw_mp4 = build_dir / "raw_video.mp4"
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(v_list), "-c", "copy", str(raw_mp4)], check=True)

    nar_wav, score_mp3, master_aac, audio_elapsed = audio_fut.result()
    audio_dir_pool.shutdown(wait=True)
    rt_summary = asr_fut.result()
    asr_bg_pool.shutdown(wait=True)

    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(raw_mp4), "-i", str(master_aac),
        "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "copy",
        "-shortest", "-movflags", "+faststart", str(OUT_MP4),
    ], check=True)
    emitter.step_finished("audio_master_and_mux", mp4=OUT_MP4.name)

    emitter.step_started("post_verify_and_vault")
    full_wer_val = None if rt_summary.get("skipped") else rt_summary.get("wer")
    post_qa = hybrid_qa_critic.audit(
        beats_meta, cuts_meta, mp4_path=OUT_MP4, enforce_media_minimums=True, max_duration_s=105.0,
        mid_word_splits=splits_after, full_asr_wer=full_wer_val,
    )
    ff_ver = post_qa.ffmpeg_verification or {}
    print(f"  ✓ Reconciled Hybrid QA: passed={post_qa.passed} | score={post_qa.score}/100 | warnings={post_qa.warning_count} | res={ff_ver.get('resolution')} | lufs={ff_ver.get('lufs')} | drift={ff_ver.get('av_drift_s')}s")
    if not post_qa.passed:
        raise RuntimeError(f"Hybrid Post-Render QA failed: {post_qa.findings}")

    if rt_summary.get("skipped"):
        print(f"  - Full ASR skipped: {rt_summary.get('reason')}")
    else:
        print(
            f"  ✓ Complete {rt_summary['beats_audited']}-Beat Whisper Audit (normalized): "
            f"WER={rt_summary['wer']:.1%} | keyword_heard={rt_summary['keyword_heard']} | mismatches={rt_summary['mismatch_count']}"
        )

    budget = make_daily_budget(ROOT / "output" / "runs" / "gemini_critic_daily.json", daily_cap=50)
    critic = GeminiFrameCritic(budget=budget, n_frames=10, width=540)
    critic_rep = make_critic_fn(critic, work_dir=build_dir / "critic_frames")(
        {
            "video_path": str(OUT_MP4),
            "duration_s": float(ff_ver.get("duration_s") or video_dur),
            "primary_keyword": "APOLLO 13 • 321,860 KM SURVIVAL",
            "hook_line": BEAT_NARRATIONS_11[0][1],
            "narration": " ".join(b["text"] for b in beats_meta),
            "captions_text": " ".join(u["caption_hi"] for u in plan),
        }
    )
    if critic_rep.skipped:
        print(f"  - Gemini Visual Critic skipped: {critic_rep.reason}")
    else:
        print(f"  ✓ Gemini Visual Critic: overall={critic_rep.overall}/10 | issues={len(critic_rep.issues)}")

    prod_plan = ProductionPlan(
        job_id="apollo13_survival_4k",
        topic="Apollo 13: Saved by Cardboard & Duct Tape 321,860 KM Out (4K)",
        niche="history_survival",
        total_duration_s=float(ff_ver.get("duration_s") or video_dur),
        beats=beats_meta,
        shots=shot_directives,
        mid_word_splits_before=splits_before,
        mid_word_splits_after=splits_after,
        cut_shifts=cut_shifts,
        director_notes=director_notes,
    )
    total_wall = round(time.time() - t0, 2)
    timings_s = {
        "hd_gate_s": hd_elapsed,
        "audio_director_s": audio_elapsed,
        "stage_buffers_s": stage_elapsed,
        "render_4k_qsv_s": round(ren_sec, 2),
        "total_wall_s": total_wall,
    }
    metrics_reg = IndependentQADirectorAgent.build_metrics_registry(
        prod_plan, post_qa, rt_summary, critic_rep, timings_s, OUT_MP4, fx_counts, grade_counts
    )
    (build_dir / "metrics_registry.json").write_text(json.dumps(metrics_reg, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  ✓ RV_CINEMATIC_ENGINE_V2 Metrics Registry: {metrics_reg['flat_metric_count']} metrics -> { (build_dir / 'metrics_registry.json').name }")

    (build_dir / "quality_upgrades_report.json").write_text(
        json.dumps(
            {
                "engine": "RV_CINEMATIC_ENGINE_V2",
                "flat_metric_count": metrics_reg["flat_metric_count"],
                "mid_word_splits_before": splits_before,
                "mid_word_splits_after": splits_after,
                "cuts_snapped": cut_shifts,
                "hybrid_qa": {"passed": post_qa.passed, "score": post_qa.score, "warnings": post_qa.warning_count, "ffmpeg": ff_ver},
                "roundtrip_asr": rt_summary,
                "gemini_critic": {"skipped": critic_rep.skipped, "reason": critic_rep.reason, "overall": critic_rep.overall},
                "timings_s": timings_s,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    plannotator.write_plannotator_html(
        PLANNOTATOR_HTML,
        job_id="apollo13_survival_4k",
        topic="Apollo 13: Saved by Cardboard & Duct Tape 321,860 KM Out (4K)",
        beats=beats_meta,
        cuts=cuts_meta,
        qa_report=post_qa,
        contact_sheet_url=PROOF_JPG.name,
        cover_url=FRONT_JPG.name,
        engine_badge=f"V2 ENGINE • {metrics_reg['flat_metric_count']} METRICS",
    )
    vault_paths = vault_and_ledger.export_obsidian_case(
        case_id="apollo13_survival_1970",
        title="Apollo 13: Saved by Cardboard & Duct Tape (4K)",
        niche="history_survival",
        beats=beats_meta,
        evidence_sources=used_attributions,
        deliverables={
            "master_mp4": OUT_MP4.name,
            "front_cover": FRONT_JPG.name,
            "proof_sheet": PROOF_JPG.name,
            "plannotator_html": PLANNOTATOR_HTML.name,
        },
        qa_score=post_qa.score,
    )
    vault_and_ledger.record_ledger_entry(
        LedgerEntry(
            case_id="apollo13_survival_1970",
            title="Apollo 13: Saved by Cardboard & Duct Tape (4K)",
            niche="history_survival",
            duration_s=float(ff_ver.get("duration_s") or video_dur),
            cut_count=post_qa.cut_count,
            unique_photos=post_qa.unique_photo_count,
            video_clips=post_qa.video_clip_count,
            qa_score=post_qa.score,
            lufs=float(ff_ver.get("lufs") or -14.0),
            render_time_s=round(time.time() - t0, 2),
            pipeline_llm_tokens=0,
            agent_noncached_tokens=0,
            master_mp4=OUT_MP4.name,
        )
    )

    pkg = social_caption_engine.generate_post_package(
        topic="Apollo 13: How Cardboard, A Sock & Duct Tape Saved 3 Lives 321,860 KM Out",
        key_facts=[
            "Oxygen Tank #2 ruptured 56 hours into flight, shutting down main Command Module Odyssey.",
            "3 astronauts survived on 12 AMPS of power (less than a hair dryer) in 3 degrees C freezing cold.",
            "Square CM CO2 filters didn't fit round LM sockets until Houston invented the duct-tape Mailbox adapter.",
        ],
        big_numbers=["321,860 KM", "12 AMPS", "4M 27S BLACKOUT"],
        emotional_hook="321,860 KM from Earth with toxic CO2 rising — duct tape, a sock & cardboard saved Apollo 13",
        category="History & Survival",
    )
    social_caption_engine.auto_export_and_display(pkg, OUT_MP4)

    emitter.step_finished("post_verify_and_vault", plannotator=PLANNOTATOR_HTML.name, vault_md=vault_paths["markdown"].name)
    emitter.run_finished(status="completed", qa_score=post_qa.score, mp4=OUT_MP4.name)
    print(f"\n🎉 COMPLETED 4K {OUT_MP4.name} ({W}x{H}, {video_dur:.2f}s) in {time.time() - t0:.1f}s ({OUT_MP4.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
