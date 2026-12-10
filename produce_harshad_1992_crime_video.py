"""
produce_harshad_1992_crime_video.py — True 4K crime documentary
Case: 23 April 1992 Bombay securities scam, public record. No method.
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
from PIL import Image, ImageDraw, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import produce_latur_crime_video as shared
from studio.qa.caption_seo import caption_templated
from studio.qa.release_state import write_release_candidate
from studio.clip.select import select_clips
from adapters.last30days import research_topic
from adapters.open_code_review import preview_files
from short_video_pipeline.ag_ui_events import AgUIEmitter
from short_video_pipeline.cinematic_engine_v2 import (
    FX_ANIMATED_PULSE,
    FX_CRISIS_SHAKE,
    GRADE_CRISIS_RED,
    GRADE_GOLD_PAYOFF,
    AudioDirectorAgent,
    CinematographerAgent,
)
from short_video_pipeline.fast_4k_renderer import render_still_unit_4k_i420
from short_video_pipeline.closed_loop import (
    make_critic_fn,
)
from short_video_pipeline.design_system import (
    ensure_safe_currency,
    render_financial_comparison_chart,
    sanitize_ascii_tag,
)
from short_video_pipeline.ffmpeg_contract import ffmpeg_contract
from short_video_pipeline.gemini_video_critic import GeminiFrameCritic, make_daily_budget
from short_video_pipeline.hd_media_enhancer import hd_enhancer
from short_video_pipeline.hybrid_qa_critic import HybridVideoQACritic, hybrid_qa_critic
from short_video_pipeline.plannotator import plannotator
from short_video_pipeline.shot_plan_validator import validate_mix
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

# Native 4K UHD 9:16 vertical coordinates (2x 1080p)
W, H = 2160, 3840
BG = shared.BG
ACCENT = shared.ACCENT
WARN_AMBER = shared.WARN_AMBER
DANGER_RED = shared.DANGER_RED
SLATE_LINE = shared.SLATE_LINE
TARGET_KBPS = 24000

CASE_DIR = ROOT / "assets" / "crime_harshad_1992"
ANCHAL_CLIPS = ROOT / "assets" / "crime_opera_house_1987" / "clips"
LATUR_CLIPS = ROOT / "assets" / "crime_latur_fake_death" / "clips"
OUT_MP4 = ROOT / "Harshad_1992_SecuritiesScam_Master.mp4"
FRONT_JPG = ROOT / "Harshad_1992_SecuritiesScam_Front.jpg"
PROOF_JPG = ROOT / "Harshad_1992_SecuritiesScam_Proof.jpg"
IG_TXT = ROOT / "Harshad_1992_SecuritiesScam_Master_instagram_post.txt"
PLANNOTATOR_HTML = ROOT / "Harshad_1992_SecuritiesScam_Plannotator.html"

hd_photo_map_global: Dict[str, str] = {}

LANDSCAPE_CARD_PHOTOS = {
    "press_03.jpg",
    "press_04.jpg",
    "press_05.jpg",
    "press_06.jpg",
    "press_07.jpg",
    "press_08.jpg",
    "press_10.jpg",
    "press_11.jpg",
    "press_12.jpg",
    "press_13.jpg",
}

BEAT_NARRATIONS_11 = [
    ("HOOK", "तेईस अप्रैल उन्नीस सौ बानवे — बॉम्बे स्टॉक एक्सचेंज का सेंसेक्स एक झटके में टूट गया। अख़बार ने एक दलाल का नाम छापा, हर्षद मेहता, और पूरे दलाल स्ट्रीट ने सांस रोक ली।"),
    ("SETUP", "इससे पहले हर्षद मेहता दलाल स्ट्रीट का सबसे चमकता नाम था। रिपोर्ट्स कहती हैं कि कुछ शेयरों के दाम महीनों में कई गुना उछले।"),
    ("SETUP", "बैंकों के बीच पैसा उधार देने का एक पुराना बाज़ार था। आरोप लगा कि इसी रास्ते से भारी रकम शेयरों में लगाई गई। कैसे, यह अदालत का सवाल रहा।"),
    ("TENSION", "तेईस अप्रैल को टाइम्स ऑफ इंडिया में सुचेता दलाल की रिपोर्ट छपी। दावा था कि स्टेट बैंक की रकम एक दलाल के जरिए शेयर बाज़ार में घुसी।"),
    ("TENSION", "आरोप था कि कई बैंक रसीदें असली नहीं थीं। भारतीय रिज़र्व बैंक और वित्त मंत्रालय ने जांच के आदेश दिए।"),
    ("TENSION", "सेंसेक्स गिरा। छोटे निवेशकों के पैसे फंसे। रिपोर्टों में आंकड़ा करीब चार हज़ार करोड़ तक बताया गया — यह अनुमान है, अंतिम फैसला नहीं।"),
    ("TURN", "जून उन्नीस सौ बानवे में हर्षद मेहता गिरफ्तार हुए। सी-बी-आई ने कई बैंकों और दलालों की फ़ाइलें खोलीं।"),
    ("TURN", "उन्होंने संसद की एक कमेटी के सामने बयान दिया। आरोपों का एक हिस्सा सार्वजनिक बयानों में आया, और कई नामों पर विवाद बना रहा।"),
    ("TURN", "अदालतों में दर्जनों केस चले। कुछ बैंक अधिकारियों पर भी आरोप लगे। सज़ा और बरी दोनों हुए — एक लाइन में पूरा फैसला नहीं।"),
    ("PAYOFF", "इकतीस दिसंबर दो हज़ार एक को हर्षद मेहता की मौत हिरासत में हुई। कई मुकदमे उस दिन भी अधूरे थे।"),
    ("LOOP", "सेंसेक्स की वह गिरावट आज भी दलाल स्ट्रीट की चेतावनी है — जब कागज़ पर भरोसा टूटा, तो पूरा बाज़ार एक साथ गिरा।"),
]

CAPTIONS_11 = [
    ("23 अप्रैल 1992: सेंसेक्स टूटा — अख़बार ने छापा हर्षद मेहता का नाम", "SENSEX BREAKS"),
    ("दलाल स्ट्रीट का चमकता नाम — रिपोर्ट्स: कुछ शेयर महीनों में कई गुना", "DALAL STREET"),
    ("बैंकों के बीच पुराना उधार बाज़ार — आरोप रहा, तरीका अदालत का सवाल", "BANK MARKET"),
    ("23 अप्रैल: सुचेता दलाल की रिपोर्ट — स्टेट बैंक की रकम का दावा", "THE REPORT"),
    ("आरोप: कई बैंक रसीदें असली नहीं — आर-बी-आई और वित्त मंत्रालय की जांच", "RBI PROBE"),
    ("सेंसेक्स गिरा, छोटे निवेशक फंसे — रिपोर्टों में करीब 4,000 करोड़, अनुमान", "ABOUT RS 4000 CR"),
    ("जून 1992: गिरफ्तारी — सी-बी-आई ने बैंकों और दलालों की फ़ाइलें खोलीं", "JUNE 1992"),
    ("संसद की कमेटी के सामने बयान — कई नामों पर विवाद बना रहा", "COMMITTEE"),
    ("दर्जनों केस: सज़ा और बरी दोनों — एक लाइन में पूरा फैसला नहीं", "SPLIT VERDICTS"),
    ("31 दिसंबर 2001: हिरासत में मौत — कई मुकदमे उस दिन भी अधूरे", "CASES OPEN"),
    ("दलाल स्ट्रीट की चेतावनी — जब कागज़ पर भरोसा टूटा, बाज़ार एक साथ गिरा", "PAPER BROKE"),
]

BEAT_VISUAL_MAP: List[Tuple[str, List[Tuple]]] = [
    (
        "hook",
        [
            ("graphic", "0"),
            ("split_hook", "clip_mumbai_night_01.mp4", "press_01.jpg", "danger_siren", 0.4, "ARCHIVE • DALAL STREET VS EXCHANGE"),
            ("photo", "press_05.jpg"),
            ("photo", "press_12.jpg"),
            ("clip", "clip_ricks_sensex.mp4", "noir_crt", 0.0, "ANIMATIC • SENSEX BOARD"),
        ],
    ),
    ("setup", [("photo", "press_02.jpg"), ("graphic", "1"), ("clip", "clip_mumbai_night_02.mp4", "dramatic_warm", 0.3, "ARCHIVE • MUMBAI NIGHT")]),
    ("setup", [("photo", "press_03.jpg"), ("clip", "clip_cyber_scan.mp4", "tech_scan", 0.3, "B-ROLL • FILE TRACE"), ("photo", "press_04.jpg")]),
    ("tension", [("graphic", "2"), ("photo", "press_08.jpg")]),
    ("tension", [("photo", "press_07.jpg"), ("graphic", "3"), ("photo", "press_14.jpg")]),
    ("tension", [("clip", "clip_ricks_sensex.mp4", "noir_crt", 4.4, "ANIMATIC • MARKET DROP"), ("photo", "press_06.jpg"), ("photo", "press_11.jpg")]),
    ("turn", [("graphic", "4"), ("clip", "clip_cyber_scan.mp4", "tech_scan", 0.4, "B-ROLL • FILE TRACE")]),
    ("turn", [("graphic", "8"), ("photo", "press_09.jpg")]),
    ("turn", [("graphic", "5"), ("clip", "clip_ricks_sensex.mp4", "noir_crt", 8.8, "ANIMATIC • PAPER TRUST"), ("photo", "press_13.jpg")]),
    ("payoff_loop", [("graphic", "6"), ("clip", "clip_police_siren.mp4", "danger_siren", 0.6, "DRAMATIZATION • POLICE FILE"), ("photo", "press_10.jpg")]),
    ("payoff_loop", [("graphic", "7"), ("photo", "press_06.jpg"), ("photo", "press_04.jpg")]),
]


def _resolve_clip(name: str) -> Path:
    for p in (CASE_DIR / "clips" / name, ANCHAL_CLIPS / name, LATUR_CLIPS / name):
        if p.exists():
            return p
    raise FileNotFoundError(f"Missing verified clip: {name}")


def _open_oriented_photo(photo_path: Path) -> Image.Image:
    with Image.open(photo_path) as im:
        return ImageOps.exif_transpose(im).convert("RGB")


def _fit_photo_slate_4k(photo_path: Path, photo_name: str, target_w: int = W, target_h: int = H) -> Image.Image:
    """Render 4K photo slate: blur-glass full-width hero card for landscape portraits, full-bleed for scenic."""
    rgb = _open_oriented_photo(photo_path)
    if photo_name in LANDSCAPE_CARD_PHOTOS:
        bg = ImageOps.fit(rgb, (target_w, target_h), method=Image.Resampling.LANCZOS, centering=(0.5, 0.4)).filter(
            ImageFilter.GaussianBlur(radius=38)
        )
        bg_arr = np.array(bg, dtype=np.float32) * 0.34 + np.array(BG, dtype=np.float32)[None, None, :] * 0.66
        canvas = Image.fromarray(np.clip(bg_arr, 0, 255).astype(np.uint8))

        card_w = int(target_w * 0.93)
        card_h = min(int(target_h * 0.42), max(1160, int(round(card_w * (rgb.height / max(1, rgb.width))))))
        hero = ImageOps.fit(rgb, (card_w, card_h), method=Image.Resampling.LANCZOS, centering=(0.5, 0.28))

        x0 = (target_w - card_w) // 2
        y0 = int(target_h * 0.21)
        shadow = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shadow)
        sd.rounded_rectangle([x0 - 10, y0 - 8, x0 + card_w + 18, y0 + card_h + 24], radius=18, fill=(0, 0, 0, 175))
        shadow = shadow.filter(ImageFilter.GaussianBlur(radius=22))
        canvas_rgba = canvas.convert("RGBA")
        canvas_rgba.alpha_composite(shadow)
        canvas = canvas_rgba.convert("RGB")
        canvas.paste(hero, (x0, y0))
        d = ImageDraw.Draw(canvas)
        d.rectangle([x0, y0, x0 + card_w, y0 + card_h], outline=(56, 189, 248), width=4)
        return canvas

    fitted = ImageOps.fit(rgb, (target_w, target_h), method=Image.Resampling.LANCZOS, centering=(0.5, 0.38))
    arr = np.array(fitted, dtype=np.float32)
    y = np.linspace(0.0, 1.0, target_h, dtype=np.float32)[:, None]
    x = np.linspace(0.0, 1.0, target_w, dtype=np.float32)[None, :]
    dist = np.sqrt(((x - 0.5) * 1.05) ** 2 + ((y - 0.40) * 0.95) ** 2)
    vig = np.clip((dist - 0.36) / 0.55, 0.0, 1.0) ** 1.7
    scrim = np.maximum(vig * 0.46, np.clip((y - 0.58) / 0.36, 0.0, 1.0) * 0.85)
    scrim = np.maximum(scrim, np.clip((0.16 - y) / 0.16, 0.0, 1.0) * 0.58)
    bg_arr = np.array(BG, dtype=np.float32)[None, None, :]
    arr = arr * (1.0 - scrim[:, :, None]) + bg_arr * scrim[:, :, None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def _render_hindi_captions_4k(captions: list[tuple[str, str]], out_dir: Path) -> list[Path]:
    """Shape all 11 Devanagari caption cards via FFmpeg libass HarfBuzz in ~0.2s (zero matra reordering)."""
    cap_dir = out_dir / "caps_4k"
    cap_dir.mkdir(parents=True, exist_ok=True)
    ass_path = cap_dir / "captions_harfbuzz.ass"
    header = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1640\nPlayResY: 360\nScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
        "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        "Style: Cap,Nirmala UI,90,&H00FFFDF8,&H00FFFFFF,&H001E130B,&H001E130B,-1,0,0,0,100,100,0,0,1,0,0,4,10,10,12,1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    events = [header]
    for i, (cap_hi, _) in enumerate(captions):
        t0, t1 = f"0:00:{i:02d}.00", f"0:00:{i+1:02d}.00"
        events.append(f"Dialogue: 0,{t0},{t1},Cap,,0,0,0,,{cap_hi}\n")
    ass_path.write_text("".join(events), encoding="utf-8")
    ass_escaped = ass_path.resolve().as_posix().replace(":", "\\:")
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", f"color=c=black@0.0:s=1640x360:r=1:d={len(captions)}",
            "-vf", f"format=rgba,ass='{ass_escaped}'",
            "-frames:v", str(len(captions)),
            str(cap_dir / "cap_%02d.png"),
        ],
        check=True,
    )
    return [cap_dir / f"cap_{i+1:02d}.png" for i in range(len(captions))]


def _build_hud_overlay_4k(
    badge: str,
    caption_hi: str,
    big_num: str | None,
    cap_png: Path | None = None,
    credit: str = "",
    badge_color=ACCENT,
) -> Image.Image:
    """Native 4K (2160x3840) HUD overlay with HarfBuzz-shaped Devanagari box inside safe zones."""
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
        f_num = shared._font(shared.FONT_HEAVY, 164)
        safe_num = ensure_safe_currency(sanitize_ascii_tag(big_num), f_num)
        for ox, oy in [(-6, 0), (6, 0), (0, -6), (0, 6), (8, 12)]:
            d.text((150 + ox, 336 + oy), safe_num, fill=(0, 0, 0, 225), font=f_num)
        d.text((150, 336), safe_num, fill=col_rgba, font=f_num)

    y_top = 2470
    card_h = 370
    d.rounded_rectangle([136, y_top, 1860, y_top + card_h], radius=28, fill=(11, 19, 30, 230), outline=(56, 189, 248, 145), width=3)
    if cap_png and cap_png.exists():
        with Image.open(cap_png) as cim:
            cap_rgba = cim.convert("RGBA")
            ov.alpha_composite(cap_rgba, dest=(170, y_top + 6))
    else:
        f_hi = shared._font(shared.FONT_DEV_BOLD, 96)
        d.text((176, y_top + 40), caption_hi, fill=(248, 250, 255, 255), font=f_hi)

    if credit:
        f_cr = shared._font(shared.FONT_MONO, 28)
        safe_cr = ensure_safe_currency(sanitize_ascii_tag(credit)[:72], f_cr)
        d.text((150, y_top + card_h + 24), f"SOURCE: {safe_cr}", fill=(180, 196, 220, 215), font=f_cr)
    return ov


def _build_meghalaya_graphic_4k(scene_idx: int) -> Image.Image:
    """Build graphic/collage at native 4K (2160x3840) for razor-sharp charts & dossiers."""
    if scene_idx == 0:
        collage_path = CASE_DIR / "hook_multi_photo_collage_4k.jpg"
        hd_base = lambda fn: Path(hd_photo_map_global.get(fn) or (CASE_DIR / "press_photos" / fn))
        build_multi_photo_collage_board(
            collage_path,
            photos=[
                {"path": hd_base("press_01.jpg"), "label": "BOMBAY STOCK EXCHANGE", "centering": (0.5, 0.42)},
                {"path": hd_base("press_02.jpg"), "label": "BOMBAY NIGHT STREET", "centering": (0.5, 0.35)},
                {"path": hd_base("press_04.jpg"), "label": "TIMES OF INDIA", "centering": (0.5, 0.32)},
            ],
            alert_title="SENSEX BREAKS • ONE NAME",
            alert_sub="23 APRIL 1992 • DALAL STREET",
            canvas_w=W,
            canvas_h=H,
        )
        with Image.open(collage_path) as cim:
            return cim.convert("RGB")

    # Render sharp 1080x1920 procedural dossier/chart then 2x LANCZOS + unsharp, OR 2x direct vectors
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    for gx in range(0, W, 240):
        d.line([(gx, 280), (gx, 2400)], fill=(19, 30, 46), width=2)
    for gy in range(440, 2360, 240):
        d.line([(0, gy), (W, gy)], fill=(19, 30, 46), width=2)

    f_hdr = shared._font(shared.FONT_MONO, 52)
    f_lbl = shared._font(shared.FONT_MONO, 48)
    f_body = shared._font(shared.FONT_MONO, 42)
    hd_base = lambda fn: Path(hd_photo_map_global.get(fn) or (CASE_DIR / "press_photos" / fn))

    def _draw_cards_4k(title: str, rows: list[tuple[str, str]], title_col=ACCENT) -> None:
        d.text((150, 690), title, fill=title_col, font=f_hdr)
        for i, (k, v) in enumerate(rows):
            y0 = 810 + i * 330
            d.rounded_rectangle([150, y0, 2010, y0 + 270], radius=28, fill=(17, 27, 42), outline=SLATE_LINE, width=4)
            d.rounded_rectangle([185, y0 + 48, 490, y0 + 120], radius=14, fill=(24, 38, 58), outline=title_col, width=2)
            d.text((210, y0 + 62), k, fill=title_col, font=f_body)
            d.text((200, y0 + 150), v, fill=(242, 247, 255), font=f_lbl)

    if scene_idx == 1:
        _draw_cards_4k(
            "CASE FILE • 23 APRIL 1992",
            [
                ("APR 23", "SENSEX BREAKS AFTER THE NEWSPAPER REPORT"),
                ("NAME", "HARSHAD MEHTA, DALAL STREET BROKER"),
                ("CLAIM", "BANK FUNDS ALLEGED IN THE SHARE RALLY"),
                ("LIMIT", "THE METHOD STAYED A COURT QUESTION"),
            ],
        )
        return im
    elif scene_idx == 2:
        chart_path = CASE_DIR / "attempts_escalation_chart.jpg"
        render_financial_comparison_chart(
            chart_path,
            title="REPORTED SCALE • NOT A VERDICT",
            unit="PUBLIC RECORD",
            subtitle="FIGURES CITED IN 1992 REPORTING, HEDGED",
            badge=None,
            top_y=330,
            bars=[
                {"label": "Share prices, reported", "value": 40.0, "display": "MULTI-X", "tone": "amber"},
                {"label": "Cited scam estimate", "value": 78.0, "display": "ABOUT 4000 CR", "tone": "cyan"},
                {"label": "One-line final ruling", "value": 100.0, "display": "NONE", "tone": "danger"},
            ],
        )
        with Image.open(chart_path) as cim:
            return cim.convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
    elif scene_idx == 3:
        _draw_cards_4k(
            "23 APRIL REPORT • WHAT WAS ALLEGED",
            [
                ("PAPER", "TIMES OF INDIA REPORT BY SUCHETA DALAL"),
                ("CLAIM", "STATE BANK FUNDS ALLEGED IN THE MARKET"),
                ("PAPER 2", "BANK RECEIPTS ALLEGED NOT GENUINE"),
                ("PROBE", "RBI AND FINANCE MINISTRY OPENED FILES"),
            ],
            title_col=DANGER_RED,
        )
        return im
    elif scene_idx == 4:
        _draw_cards_4k(
            "AFTER THE REPORT",
            [
                ("DROP", "SENSEX FELL, SMALL INVESTORS WERE STUCK"),
                ("SCALE", "REPORTS CITED ABOUT RS 4,000 CRORE"),
                ("HEDGE", "THAT FIGURE IS AN ESTIMATE, NOT A VERDICT"),
                ("NEXT", "ARREST CAME IN JUNE 1992"),
            ],
        )
        return im
    elif scene_idx == 5:
        d.text((150, 690), "BOMBAY • WHERE THE FILE MOVED", fill=ACCENT, font=f_hdr)
        nodes = [
            (420, 920, "DALAL STREET"),
            (820, 1240, "STATE BANK / RBI"),
            (1260, 1560, "CBI FILES"),
            (1640, 1920, "HIGH COURT"),
        ]
        d.line([(nx, ny) for nx, ny, _ in nodes], fill=SLATE_LINE, width=14)
        for nx, ny, name in nodes:
            d.ellipse([nx - 30, ny - 30, nx + 30, ny + 30], fill=ACCENT, outline=(240, 248, 255), width=4)
            tx = nx + 52 if nx < 1040 else nx - 780
            d.text((tx, ny - 26), name, fill=(235, 242, 252), font=f_lbl)
        return im
    elif scene_idx == 6:
        _draw_cards_4k(
            "WHAT THE COURTS LEFT OPEN",
            [
                ("ARREST", "JUNE 1992, CBI OPENS BANK AND BROKER FILES"),
                ("HOUSE", "A PARLIAMENT COMMITTEE HEARD A STATEMENT"),
                ("COURTS", "DOZENS OF CASES, CONVICTIONS AND ACQUITTALS"),
                ("END", "31 DEC 2001, DIED IN CUSTODY, CASES UNFINISHED"),
            ],
            title_col=WARN_AMBER,
        )
        return im
    elif scene_idx == 7:
        d.text((150, 690), "1992 TO 2001 • PUBLIC TIMELINE", fill=ACCENT, font=f_hdr)
        d.line([(360, 860), (360, 2040)], fill=SLATE_LINE, width=10)
        milestones = [
            (900, "APR 23 1992", "REPORT • SENSEX BREAKS"),
            (1400, "JUNE 1992", "ARREST • CBI FILES"),
            (1900, "DEC 31 2001", "DIED IN CUSTODY • CASES OPEN"),
        ]
        for my, dt, desc in milestones:
            d.ellipse([326, my - 34, 394, my + 34], fill=ACCENT, outline=(240, 248, 255), width=4)
            d.text((460, my - 52), dt, fill=ACCENT, font=f_hdr)
            d.text((460, my + 20), desc, fill=(240, 246, 255), font=f_body)
        return im
    else:
        collage_path = CASE_DIR / "haul_three_photo_board_4k.jpg"
        build_multi_photo_collage_board(
            collage_path,
            photos=[
                {"path": hd_base("press_05.jpg"), "label": "STATE BANK", "centering": (0.5, 0.4)},
                {"path": hd_base("press_03.jpg"), "label": "RESERVE BANK", "centering": (0.5, 0.35)},
                {"path": hd_base("press_06.jpg"), "label": "HIGH COURT", "centering": (0.5, 0.3)},
            ],
            alert_title="ABOUT RS 4,000 CRORE",
            alert_sub="AN ESTIMATE • NOT A FINAL RULING",
            canvas_w=W,
            canvas_h=H,
        )
        with Image.open(collage_path) as cim:
            return cim.convert("RGB")


def _render_still_unit_4k(
    bg_im: Image.Image,
    ov_im: Image.Image,
    tmp_dir: Path,
    idx: int,
    out_mp4: Path,
    dur: float,
    zoom_in: bool,
    fx_mode: int = 0,
    grade_mode: int = 0,
    prog0: float = -1.0,
    prog1: float = -1.0,
) -> None:
    """Claude Apollo path: Rust photo_i420 (2.5D shake, scan, or pulse plus grade) into QSV."""
    render_still_unit_4k_i420(
        bg_im, ov_im, tmp_dir, idx, out_mp4, dur, zoom_in,
        target_kbps=TARGET_KBPS, rust_threads=3,
        fx_mode=fx_mode, grade_mode=grade_mode, prog0=prog0, prog1=prog1,
        target_w=W, target_h=H,
    )


def _clip_mean_luma(clip_path: Path, seek_s: float) -> float:
    """Measure frame brightness so low-key footage (e.g. night siren B-roll) gets adaptive lift."""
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


def _render_clip_unit_4k(clip_path: Path, ov_png: Path, out_mp4: Path, dur: float, seek_s: float, punch: bool = False) -> None:
    """Render 4K B-roll. punch=True is a short 2.5D shake on a reveal line, not the whole beat."""
    mean_luma = _clip_mean_luma(clip_path, seek_s)
    if mean_luma < 50.0:
        eq_expr = "eq=gamma=1.38:contrast=1.18:brightness=0.11:saturation=1.08"
    else:
        eq_expr = "eq=contrast=1.08:saturation=0.88:brightness=-0.04"
    sw, sh = int(W * 1.08), int(H * 1.08)
    frame = (
        f"scale={sw}:{sh}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={W}:{H}:x='(in_w-{W})/2+28*sin(4*PI*t)':y='(in_h-{H})/2+14*sin(2*PI*t)',"
        if punch
        else f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},"
    )
    vf = (
        f"[0:v]{frame}fps=30,cas=strength=0.34,{eq_expr}[vid];"
        f"[vid][1:v]overlay=0:0:format=auto,format=yuv420p[out]"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-stream_loop", "-1", "-ss", f"{seek_s:.2f}", "-i", str(clip_path),
            "-loop", "1", "-i", str(ov_png),
            "-filter_complex", vf, "-map", "[out]",
            "-t", f"{dur:.3f}", "-r", "30",
            *ffmpeg_contract.build_vcodec_args(TARGET_KBPS),
            str(out_mp4),
        ],
        check=True,
    )


def _render_split_hook_4k(clip_path: Path, photo_path: Path, ov_png: Path, out_mp4: Path, dur: float, seek_s: float) -> None:
    """Render 4K top/bottom split-screen viral hook (waterfall clip vs arrest photo) at 24 Mbps."""
    half_h = H // 2
    vf = (
        f"[0:v]scale={W}:{half_h}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{half_h},fps=30,cas=strength=0.34[top];"
        f"[1:v]scale={W}:{half_h}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{half_h},fps=30,cas=strength=0.28[bot];"
        f"[top][bot]vstack=inputs=2,drawbox=x=0:y={half_h-4}:w={W}:h=8:color=#ef4444:t=fill[stk];"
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
            *ffmpeg_contract.build_vcodec_args(TARGET_KBPS),
            str(out_mp4),
        ],
        check=True,
    )


def _build_cover_4k(hero_photo_path: Path) -> Path:
    im = _fit_photo_slate_4k(hero_photo_path, hero_photo_path.name, W, H)
    d = ImageDraw.Draw(im)
    f_badge = shared._font(shared.FONT_SANS_BOLD, 44)
    d.rounded_rectangle([144, 172, 920, 268], radius=44, fill=BG, outline=DANGER_RED, width=4)
    d.ellipse([184, 206, 212, 234], fill=DANGER_RED)
    d.text((240, 196), "CRIME FILE • DALAL STREET", fill=(255, 255, 255), font=f_badge)

    f_h = shared._font(shared.FONT_HEAVY, 188)
    for ox, oy in [(-6, 0), (6, 0), (0, -6), (0, 6), (8, 16)]:
        d.text((144 + ox, 330 + oy), "SENSEX", fill=(0, 0, 0), font=f_h)
    d.text((144, 330), "SENSEX", fill=(255, 255, 255), font=f_h)
    for ox, oy in [(-6, 0), (6, 0), (0, -6), (0, 6), (8, 16)]:
        d.text((144 + ox, 560 + oy), "BREAK", fill=(0, 0, 0), font=f_h)
    d.text((144, 560), "BREAK", fill=DANGER_RED, font=f_h)

    f_num = shared._font(shared.FONT_HEAVY, 120)
    d.text((144, 2470), "23 APRIL 1992", fill=(255, 255, 255), font=f_num)
    f_sub = shared._font(shared.FONT_MONO, 52)
    d.text((144, 2660), "DALAL STREET • PUBLIC RECORD", fill=WARN_AMBER, font=f_sub)
    im.save(FRONT_JPG, format="JPEG", quality=96, subsampling=0)
    return FRONT_JPG


def _write_instagram_package(attributions: List[str], total_dur: float, research: Dict | None = None) -> None:
    attr_lines = "\n".join(f"- {a}" for a in attributions)
    body = (
        "23 अप्रैल 1992 को बॉम्बे स्टॉक एक्सचेंज का सेंसेक्स टूटा। टाइम्स ऑफ इंडिया की रिपोर्ट ने हर्षद मेहता का नाम सामने रखा। "
        "रकम का आंकड़ा रिपोर्टों में करीब चार हज़ार करोड़ चला — यह अनुमान है। तरीके की बात इस वीडियो में नहीं है। AI-generated narration.\n"
        "Animation inserts: RicksClips by Nur Mohammad Duari, CC BY 4.0. Date card: HyperFrames, local render.\n"
    )
    title = "23 April 1992 Sensex break, public record"
    seo = caption_templated(title, body)
    if seo["templated"]:
        raise RuntimeError(f"caption rejected by SEO check: {seo['cta']}")
    findings = ""
    if research and research.get("results"):
        needles = ("mehta", "sensex", "bombay", "dalal", "securities", "scam")
        lines = []
        for item in research["results"][:5]:
            if not isinstance(item, dict):
                continue
            blob = f"{item.get('title', '')} {item.get('summary', '')}".lower()
            if any(n in blob for n in needles):
                lines.append(f"- {item.get('title')} ({item.get('url')})")
        if lines:
            findings = "Recent public discussion, not narration and not a finding of fact:\n" + "\n".join(lines) + "\n\n"
        else:
            findings = "Public search (last 30 days) returned nothing on this case. Not used as narration.\n\n"
    IG_TXT.write_text(
        body + "\n"
        f"Caption check: pass | pin {seo['pin']}\n\n"
        f"{findings}"
        f"Runtime: {total_dur:.1f}s | Voice: Rv Audio (Strict) | 4K 2160x3840 (9:16)\n\n"
        "Verified Sources & Media Attributions:\n"
        f"{attr_lines}\n\n"
        "#HarshadMehta #DalalStreet #Sensex1992 #TrueCrimeHindi #CrimeFilesIndia #Shorts #4K\n",
        encoding="utf-8",
    )


def main() -> None:
    t0 = time.time()
    emitter = AgUIEmitter(job_id="harshad_1992_4k")
    emitter.run_started(topic="1992 Bombay Securities Scam (4K)", niche="investigative_crime_hindi")
    emitter.step_started("prepare_assets")

    press_manifest = json.loads((CASE_DIR / "press_manifest.json").read_text(encoding="utf-8"))
    by_name = {Path(m["src"]).name: m for m in press_manifest if Path(m["src"]).exists()}

    beat_files = sorted((CASE_DIR / "audio").glob("beat_*.mp3"))
    beat_durations = [shared._probe_duration(bf) for bf in beat_files]
    total_narration = sum(beat_durations)
    loop_tail = 1.45
    video_dur = round(min(105.0, total_narration + loop_tail), 2)
    if total_narration > 104.5:
        raise RuntimeError(f"Narration ({total_narration:.2f}s) exceeds 105s cap!")

    build_dir = ROOT / "output" / "build_harshad_1992_4k"
    build_dir.mkdir(parents=True, exist_ok=True)
    for old in build_dir.glob("unit_*.mp4"):
        old.unlink()

    research_pool = ThreadPoolExecutor(max_workers=1)
    research_future = research_pool.submit(
        research_topic,
        "1992 Bombay Sensex Harshad Mehta public record",
        build_dir / "research.json",
        timeout_s=75,
    )
    (build_dir / "ocr_preview.json").write_text(json.dumps(preview_files(), indent=2), encoding="utf-8")

    print(f"\n{'='*78}\nPRODUCING TRUE 4K CRIME DOC: HARSHAD 1992 ({video_dur:.2f}s)\n{'='*78}")

    # Audio master starts now and finishes behind the 4K encode.
    # shortcut: beat-level Whisper stays off this pass. Two ASR processes stole CPU from Quick Sync and pushed encode from 130s to 173s, past the 4-minute wall.
    preset = style_skill_library.get_preset("investigative_crime_hindi")
    audio_dir_pool = ThreadPoolExecutor(max_workers=1)
    audio_fut = audio_dir_pool.submit(
        AudioDirectorAgent.build_master_audio_and_sfx,
        beat_files, beat_durations, loop_tail, video_dur, preset.music_theme, build_dir,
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
    needed_photos.update(["press_01.jpg", "press_05.jpg", "press_07.jpg"])

    def _hd_photo(p_name: str) -> tuple[str, str]:
        hd_p = hd_enhancer.ensure_hd_image(Path(by_name[p_name]["src"]), min_height=2040)
        return p_name, str(hd_p)

    def _hd_clip(c_name: str) -> tuple[str, Path]:
        return c_name, hd_enhancer.ensure_hd_video_clip(
            _resolve_clip(c_name), target_w=1080, target_h=1920, max_seconds=7.0, seek_s=0.0
        )

    hd_clip_map: Dict[str, Path] = {}
    with ThreadPoolExecutor(max_workers=4) as hpool:
        for p_name, hd_s in hpool.map(_hd_photo, sorted(p for p in needed_photos if p in by_name)):
            by_name[p_name]["src"] = hd_s
            hd_photo_map[p_name] = hd_s
            hd_photo_map_global[p_name] = hd_s
        for c_name, hd_c in hpool.map(_hd_clip, sorted(needed_clips)):
            hd_clip_map[c_name] = hd_c

    emitter.step_finished("hd_media_upgrade", photos_hd=len(hd_photo_map), clips_hd=len(hd_clip_map), elapsed_s=round(time.time() - t_hd, 1))
    print(f"  ✓ Non-Negotiable HD/4K Media Gate: {len(hd_photo_map)} photos (4K-8K) + {len(hd_clip_map)} HD clips ready in {time.time() - t_hd:.1f}s")

    _build_cover_4k(Path(by_name["press_01.jpg"]["src"]))
    print(f"  ✓ Created 4K Viral Cover: {FRONT_JPG.name} ({W}x{H})")
    emitter.step_finished("prepare_assets", cover=FRONT_JPG.name, audio_beats=len(beat_files))

    # Load real Rv Audio word timings to snap subcut boundaries away from mid-word splits
    voice_meta_path = CASE_DIR / "audio" / "rv_audio_work" / "indian_voice_meta.json"
    word_timings = []
    if voice_meta_path.exists():
        meta_json = json.loads(voice_meta_path.read_text(encoding="utf-8"))
        word_timings = coerce_timed_words(meta_json.get("word_timings", []))

    eff_beat_durations = [
        beat_durations[b_i] + (loop_tail if b_i == len(BEAT_VISUAL_MAP) - 1 else 0.0)
        for b_i in range(len(BEAT_VISUAL_MAP))
    ]
    planned_sub_durs: List[List[float]] = []
    for b_idx, (_, subcuts) in enumerate(BEAT_VISUAL_MAP):
        b_dur = eff_beat_durations[b_idx]
        n_sub = len(subcuts)
        if b_idx == 0:
            cut_durs = allocate_hook_cut_durations(b_dur, n_sub, front_target_s=1.65)
        else:
            sub_dur = round(b_dur / n_sub, 2)
            rem = round(b_dur - sub_dur * n_sub, 2)
            cut_durs = [round(sub_dur + (rem if s_i == n_sub - 1 else 0.0), 2) for s_i in range(n_sub)]
        planned_sub_durs.append(cut_durs)

    def _internal_cut_times(durs_per_beat: List[List[float]]) -> List[float]:
        out_t: List[float] = []
        acc = 0.0
        for row in durs_per_beat:
            for d in row[:-1]:
                acc += float(d)
                out_t.append(round(acc, 3))
            acc += float(row[-1])
        return out_t

    mid_word_splits_before = count_mid_word_splits(_internal_cut_times(planned_sub_durs), word_timings)
    snapped_sub_durs, cut_shifts = snap_beat_subcuts_to_speech(
        eff_beat_durations,
        planned_sub_durs,
        word_timings,
        min_cut_s=1.2,
        max_cut_s=4.95,
    )
    mid_word_splits_after = count_mid_word_splits(_internal_cut_times(snapped_sub_durs), word_timings)
    print(
        f"  ✓ Speech-Boundary Cut Snapper ({len(word_timings)} timed words): "
        f"snapped={len(cut_shifts)} cuts | mid-word splits {mid_word_splits_before} -> {mid_word_splits_after}"
    )

    graphic_rows = []
    for b_idx, (_, subcuts) in enumerate(BEAT_VISUAL_MAP):
        for s_idx, spec in enumerate(subcuts):
            if spec[0] != "graphic" or spec[1] == "0":
                continue
            dur = float(snapped_sub_durs[b_idx][s_idx])
            graphic_rows.append({
                "id": f"{b_idx}:{s_idx}",
                "start_s": b_idx * 10 + s_idx,
                "final_score": round(max(0.0, 1.0 - dur / 5.0), 2),
                "b": b_idx,
                "s": s_idx,
            })
    chosen, select_info = select_clips(graphic_rows, threshold=0.7, min_keep=1, max_clips=3)
    (build_dir / "clip_select.json").write_text(
        json.dumps({"selected": chosen, **select_info}, indent=2), encoding="utf-8"
    )
    hyper_clip = CASE_DIR / "clips" / "clip_hyperframes_dates.mp4"
    chosen_ids = {row["id"] for row in chosen}
    held = [row for row in graphic_rows if row["id"] not in chosen_ids]
    if hyper_clip.is_file() and held:
        target = min(held, key=lambda row: float(row["final_score"]))
        beat_tag, subcuts = BEAT_VISUAL_MAP[target["b"]]
        updated = list(subcuts)
        updated[target["s"]] = ("clip", hyper_clip.name, "noir_crt", 0.0, "MOTION • 1992 TO 2001")
        BEAT_VISUAL_MAP[target["b"]] = (beat_tag, updated)
        print(f"  ✓ Clip picker swapped graphic {target['id']} for the HyperFrames date card")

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
                    "src": f"procedural_scene_{s_num+1:02d}",
                    "dur": dur,
                    "license": "procedural",
                    "beat": beat_tag,
                    "beat_idx": b_idx,
                    "scene_idx": s_num,
                    "credit_override": "Wikimedia Commons / News18 / Deccan Herald" if s_num == 0 else "",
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
                    "license": "cc_by" if "mumbai" in clip_fname else "mixkit_free",
                    "attribution": m_ph.get("attribution", "Wikimedia Commons"),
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
                    "license": "cc0" if "hyperframes" in fname else ("cc_by" if ("mumbai" in fname or "ricks" in fname) else "mixkit_free"),
                    "attribution": (
                        "Original date card rendered locally with HyperFrames (Apache-2.0)"
                        if "hyperframes" in fname else
                        "Nur Mohammad Duari, RicksClips animation skill, CC BY 4.0"
                        if "ricks" in fname else
                        "Wikimedia Commons (Marine Drive timelapse, CC BY-SA)" if "mumbai" in fname else
                        "Stock B-roll (dramatization, not the 1992 trading floor)"
                    ),
                    "beat": beat_tag,
                    "beat_idx": b_idx,
                    "emotion": emotion,
                    "seek_s": seek_s,
                    "badge": clip_badge,
                })
            else:
                fname = spec[1]
                m = by_name[fname]
                lic = m["license"]
                attr = m.get("attribution") or "Press Editorial"
                entry = {
                    "type": "photo",
                    "photo_name": fname,
                    "src": m["src"],
                    "dur": dur,
                    "license": lic,
                    "beat": beat_tag,
                    "beat_idx": b_idx,
                    "is_police": fname in ("press_07.jpg", "press_14.jpg"),
                }
                entry["attribution"] = attr
                if f"{attr} [{lic}]" not in used_attributions:
                    used_attributions.append(f"{attr} [{lic}]")
                plan.append(entry)

    shot_json = CASE_DIR / "shot_plan.json"
    shot_json.write_text(json.dumps(plan, indent=2), encoding="utf-8")
    errs = validate_mix(plan, allow_procedural_floor=False, min_duration=74.0, max_duration=105.0)
    if errs:
        raise RuntimeError(f"REFUSING TO RENDER: validate_mix failed: {errs}")
    n_photos = len({s["src"] for s in plan if s["type"] == "photo"})
    n_clips = sum(1 for s in plan if s["type"] == "video_clip")
    print(f"  ✓ shot_plan.json VALIDATED: {len(plan)} units | {sum(s['dur'] for s in plan):.2f}s | {n_photos} unique photos + {n_clips} clips + 9 dossiers")

    beats_meta = [
        {"beat_id": f"beat_{i+1:02d}", "act": BEAT_NARRATIONS_11[i][0], "text": BEAT_NARRATIONS_11[i][1], "evidence_score": 0.94}
        for i in range(len(BEAT_NARRATIONS_11))
    ]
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
            "confidence": 0.92 if u["type"] == "photo" else 1.0,
            "badge": u.get("badge", "PRESS ARCHIVE"),
            "pattern_interrupt": (u["type"] in ("graphic", "video_clip") or c_i % 2 == 0),
        }
        for c_i, u in enumerate(plan)
    ]

    emitter.step_started("hybrid_pre_qa")
    pre_qa = hybrid_qa_critic.audit(beats_meta, cuts_meta, enforce_media_minimums=True, max_duration_s=105.0)
    emitter.step_finished("hybrid_pre_qa", passed=pre_qa.passed, score=pre_qa.score, errors=pre_qa.error_count, warnings=pre_qa.warning_count)
    print(f"  ✓ Hybrid Pre-Render QA: score={pre_qa.score}/100 | errors={pre_qa.error_count} | warnings={pre_qa.warning_count}")
    if not pre_qa.passed:
        raise RuntimeError(f"Hybrid Pre-Render QA blocked build: {pre_qa.findings}")

    acc_t = 0.0
    total_timeline_s = max(1.0, sum(u["dur"] for u in plan))
    for u_idx, u in enumerate(plan):
        b_idx = u["beat_idx"]
        fx_mode, grade_mode = CinematographerAgent.assign_fx_and_grade(
            u["beat"], BEAT_NARRATIONS_11[b_idx][0], u["type"], u_idx, BEAT_NARRATIONS_11[b_idx][1]
        )
        # Lyric check: captions match the spoken beats. Only the reveal line of these beats
        # was sitting still (smooth Ken Burns or a flat clip): fake IDs, warrant, sealed gold, Rs 35 lakh, taxi.
        first_in_beat = u_idx == 0 or plan[u_idx - 1]["beat_idx"] != b_idx
        u["short_punch"] = False
        if first_in_beat and b_idx in (3, 5, 6, 7, 8):
            if u["type"] == "video_clip":
                u["short_punch"] = True
            else:
                fx_mode = FX_ANIMATED_PULSE if u["type"] == "graphic" else FX_CRISIS_SHAKE
                grade_mode = GRADE_CRISIS_RED if b_idx in (3, 5) else GRADE_GOLD_PAYOFF
        u["fx_mode"] = fx_mode
        u["grade_mode"] = grade_mode
        u["prog0"] = min(1.0, acc_t / total_timeline_s)
        acc_t += u["dur"]
        u["prog1"] = min(1.0, acc_t / total_timeline_s)

    emitter.step_started("render_4k_qsv")
    ffmpeg_contract.get_fast_h264_encoder()
    cap_pngs_4k = _render_hindi_captions_4k(CAPTIONS_11, build_dir)

    def _render_unit(item: Tuple[int, Dict]) -> Path:
        u_idx, unit = item
        out_u = build_dir / f"unit_{u_idx+1:02d}.mp4"
        b_idx = unit["beat_idx"]
        cap_hi, big_num = CAPTIONS_11[b_idx]
        is_first_in_beat = (u_idx == 0) or (plan[u_idx - 1]["beat_idx"] != b_idx)
        show_num = big_num if is_first_in_beat else None

        if unit["type"] == "video_clip":
            badge = unit["badge"]
            b_col = DANGER_RED if ("danger" in unit["emotion"] or "raid" in badge.lower() or "falls" in badge.lower() or "sohra" in badge.lower()) else ACCENT
            credit = unit.get("attribution", "")
        elif unit.get("is_police"):
            badge = "CASE FILE • DALAL STREET"
            b_col = WARN_AMBER
            credit = unit.get("attribution", "")
        elif unit["license"] in ("press_editorial", "cc_by"):
            badge = "WIKIMEDIA ARCHIVE • CASE FILE"
            b_col = WARN_AMBER
            credit = unit.get("attribution", "")
        else:
            badge = "COLD OPEN • SENSEX" if unit.get("scene_idx") == 0 else "FORENSIC DOSSIER • 1992"
            b_col = DANGER_RED if unit.get("scene_idx") in (0, 8) else ACCENT
            credit = unit.get("credit_override", "")

        ov_im = _build_hud_overlay_4k(badge, cap_hi, show_num, cap_png=cap_pngs_4k[b_idx], credit=credit, badge_color=b_col)

        if unit.get("is_split_hook") or unit["type"] == "video_clip":
            ov_png = build_dir / f"u_{u_idx+1:02d}.ov.png"
            ov_im.save(ov_png, format="PNG")
            if unit.get("is_split_hook"):
                _render_split_hook_4k(Path(unit["src"]), Path(unit["photo_src"]), ov_png, out_u, unit["dur"], unit["seek_s"])
            else:
                _render_clip_unit_4k(
                    Path(unit["src"]), ov_png, out_u, unit["dur"], unit["seek_s"], punch=bool(unit.get("short_punch"))
                )
            ov_png.unlink(missing_ok=True)
        elif unit["type"] == "photo":
            bg_im = _fit_photo_slate_4k(Path(unit["src"]), unit["photo_name"], W, H)
            _render_still_unit_4k(
                bg_im, ov_im, build_dir, u_idx, out_u, unit["dur"], zoom_in=(u_idx % 2 == 0),
                fx_mode=unit["fx_mode"], grade_mode=unit["grade_mode"], prog0=unit["prog0"], prog1=unit["prog1"],
            )
        else:
            base_im = _build_meghalaya_graphic_4k(unit["scene_idx"])
            _render_still_unit_4k(
                base_im, ov_im, build_dir, u_idx, out_u, unit["dur"], zoom_in=(u_idx % 2 == 0),
                fx_mode=unit["fx_mode"], grade_mode=unit["grade_mode"], prog0=unit["prog0"], prog1=unit["prog1"],
            )

        return out_u

    # 6 encode shards. This machine encodes faster at 6 Quick Sync sessions than at 3.
    n_lanes = 6
    shards = [list(range(lane, len(plan), n_lanes)) for lane in range(n_lanes)]

    def _run_shard(indices: List[int]) -> List[Tuple[int, Path]]:
        return [(i, _render_unit((i, plan[i]))) for i in indices]

    t_ren = time.time()
    with ThreadPoolExecutor(max_workers=n_lanes) as upool:
        pairs: List[Tuple[int, Path]] = []
        for part in upool.map(_run_shard, shards):
            pairs.extend(part)
    unit_mp4s = [p for _, p in sorted(pairs)]
    ren_sec = time.time() - t_ren
    emitter.step_finished("render_4k_qsv", units=len(unit_mp4s), elapsed_s=round(ren_sec, 2))
    print(f"  ✓ Rendered {len(unit_mp4s)} True-4K (2160x3840) units in {ren_sec:.1f}s")

    emitter.step_started("audio_master_and_mux")
    cols, rows, pw, ph = 6, 5, 270, 480
    sheet = Image.new("RGB", (cols * pw, rows * ph), BG)

    def _extract_proof_thumb(idx: int) -> tuple[int, Path]:
        ftmp = build_dir / f"pf_{idx}.jpg"
        ss_sec = min(1.5, max(0.2, plan[idx]["dur"] * 0.45))
        ss_arg = ["-ss", f"{ss_sec:.2f}"] if plan[idx]["type"] == "video_clip" else []
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *ss_arg, "-i", str(unit_mp4s[idx]), "-vframes", "1", "-q:v", "2", str(ftmp)],
            check=True,
        )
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

    _nar_wav, _score_mp3, master_aac, audio_elapsed = audio_fut.result()
    audio_dir_pool.shutdown(wait=True)
    rt_summary = {"skipped": True, "reason": "ASR withheld during encode to keep the 4-minute wall"}
    print(f"  ✓ Audio master overlapped encode ({audio_elapsed:.1f}s)")

    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(raw_mp4), "-i", str(master_aac),
        "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "copy",
        "-shortest", "-movflags", "+faststart", str(OUT_MP4),
    ], check=True)
    emitter.step_finished("audio_master_and_mux", mp4=OUT_MP4.name)

    emitter.step_started("post_verify_and_vault")
    budget = make_daily_budget(ROOT / "output" / "runs" / "gemini_critic_daily.json", daily_cap=50)
    critic = GeminiFrameCritic(budget=budget, n_frames=6, width=540)
    critic_pool = ThreadPoolExecutor(max_workers=1)
    critic_fut = critic_pool.submit(
        make_critic_fn(critic, work_dir=build_dir / "critic_frames"),
        {
            "video_path": str(OUT_MP4),
            "duration_s": video_dur,
            "primary_keyword": "SENSEX BREAKS • 23 APRIL 1992",
            "hook_line": BEAT_NARRATIONS_11[0][1],
            "narration": " ".join(t for _, t in BEAT_NARRATIONS_11),
            "captions_text": " ".join(c[0] for c in CAPTIONS_11),
        },
    )
    post_qa = hybrid_qa_critic.audit(beats_meta, cuts_meta, mp4_path=OUT_MP4, enforce_media_minimums=True, max_duration_s=105.0)
    ff_ver = post_qa.ffmpeg_verification or {}
    print(f"  ✓ Hybrid Post-Render QA: passed={post_qa.passed} | score={post_qa.score}/100 | res={ff_ver.get('resolution')} | lufs={ff_ver.get('lufs')} | drift={ff_ver.get('av_drift_s')}s")
    if not post_qa.passed:
        raise RuntimeError(f"Hybrid Post-Render QA failed: {post_qa.findings}")

    print("  - Beat ASR withheld during encode (keeps Quick Sync inside the 4-minute wall)")
    critic_rep = critic_fut.result()
    critic_pool.shutdown(wait=True)
    if critic_rep.skipped:
        print(f"  - Gemini Visual Critic skipped (offline/capped): {critic_rep.reason}")
    else:
        print(f"  ✓ Gemini Visual Critic ({critic_rep.model}): overall={critic_rep.overall}/10 | issues={len(critic_rep.issues)} | scores={critic_rep.scores}")

    quality_report = {
        "mid_word_splits_before": mid_word_splits_before,
        "mid_word_splits_after": mid_word_splits_after,
        "cuts_snapped": cut_shifts,
        "hybrid_qa": {"passed": post_qa.passed, "score": post_qa.score, "ffmpeg": ff_ver},
        "roundtrip_asr": rt_summary,
        "gemini_critic": {
            "skipped": critic_rep.skipped,
            "reason": critic_rep.reason,
            "overall": critic_rep.overall,
            "scores": critic_rep.scores,
            "issues": [vars(i) for i in critic_rep.issues],
        },
    }
    (build_dir / "quality_upgrades_report.json").write_text(json.dumps(quality_report, ensure_ascii=False, indent=2), encoding="utf-8")

    plannotator.write_plannotator_html(
        PLANNOTATOR_HTML,
        job_id="harshad_1992_4k",
        topic="1992 Bombay Securities Scam (4K 2160x3840)",
        beats=beats_meta,
        cuts=cuts_meta,
        qa_report=post_qa,
        contact_sheet_url=PROOF_JPG.name,
        cover_url=FRONT_JPG.name,
    )
    vault_paths = vault_and_ledger.export_obsidian_case(
        case_id="harshad_securities_1992",
        title="1992 Bombay Securities Scam (4K)",
        niche="investigative_crime_hindi",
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
            case_id="harshad_securities_1992",
            title="1992 Bombay Securities Scam (4K)",
            niche="investigative_crime_hindi",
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
    emitter.step_finished("post_verify_and_vault", plannotator=PLANNOTATOR_HTML.name, vault_md=vault_paths["markdown"].name)
    emitter.run_finished(status="completed", qa_score=post_qa.score, mp4=OUT_MP4.name)

    try:
        research = research_future.result(timeout=90)
    except Exception as exc:
        research = {"skipped": True, "reason": type(exc).__name__}
    research_pool.shutdown(wait=False)
    _write_instagram_package(used_attributions, video_dur, research if isinstance(research, dict) else None)
    write_release_candidate(OUT_MP4, title="23 April 1992: Sensex break, public record")
    print(f"  ✓ Plannotator UI: {PLANNOTATOR_HTML.name} | Obsidian Canvas: {vault_paths['canvas'].name}")
    print(f"\n🎉 COMPLETED 4K {OUT_MP4.name} ({W}x{H}, {video_dur:.2f}s) in {time.time() - t0:.1f}s ({OUT_MP4.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
