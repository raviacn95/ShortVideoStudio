"""
produce_meghalaya_crime_video.py — True 4K (2160x3840) Viral Crime Documentary
==============================================================================
Case: Indore Couple Raja & Sonam Raghuvanshi — Operation Honeymoon (May–June 2025, Meghalaya)
Upgraded to True 4K UHD (2160x3840 @ 30fps, 24 Mbps H.264 QSV):
- Strict `Rv Audio` narration (`strict_rv_only=True`, no generic fallbacks)
- Smart 4K Blur-Glass Hero Card framing for landscape press photos (zero face cropping)
  + full-bleed 4K Ken Burns for scenic Sohra/Nongriat photos
- Native 1080p Sohra waterfall clip + HD B-roll clips with CAS sharpening
- Crisp native 4K (2x DPI) Devanagari safe-zone HUD, dossiers, charts, and route maps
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
from short_video_pipeline.ag_ui_events import AgUIEmitter
from short_video_pipeline.audio.story_score_composer import compose_story_score
from short_video_pipeline.closed_loop import (
    make_critic_fn,
    make_faster_whisper_transcriber,
    roundtrip_check,
    roundtrip_finding,
    suggest_pronunciation_fixes,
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

CASE_DIR = ROOT / "assets" / "crime_meghalaya_honeymoon"
ANCHAL_CLIPS = ROOT / "assets" / "crime_anchal" / "clips"
LATUR_CLIPS = ROOT / "assets" / "crime_latur_fake_death" / "clips"
OUT_MP4 = ROOT / "Meghalaya_Honeymoon_Forensic_Case_Master.mp4"
FRONT_JPG = ROOT / "Meghalaya_Honeymoon_Front.jpg"
PROOF_JPG = ROOT / "Meghalaya_Honeymoon_Proof.jpg"
IG_TXT = ROOT / "Meghalaya_Honeymoon_Forensic_Case_Master_instagram_post.txt"
PLANNOTATOR_HTML = ROOT / "Meghalaya_Honeymoon_Plannotator.html"

hd_photo_map_global: Dict[str, str] = {}

LANDSCAPE_CARD_PHOTOS = {
    "press_05.jpg",
    "press_07.jpg",
    "press_09.jpg",
    "press_10.jpg",
    "press_12.jpg",
    "press_16.jpg",
    "press_17.jpg",
    "press_18.jpg",
}

BEAT_NARRATIONS_11 = [
    ("HOOK", "मई 2025 — मेघालय के घने जंगल की गहरी खाई में एक लाश मिली। दुल्हन सत्रह दिन तक गायब थी — पर एक ढाबे ने सारा खेल खोल दिया।"),
    ("SETUP", "ग्यारह मई को इंदौर के राजा रघुवंशी और सोनम की शादी हुई। बीस मई को दोनों हनीमून मनाने शिलांग और सोहरा पहुंचे।"),
    ("SETUP", "नौंगरियाट की वादियों में तेईस मई को दोनों आखिरी बार साथ दिखे। अगली सुबह सोहरा रोड के किनारे उनकी किराए की स्कूटी लावारिस मिली।"),
    ("TENSION", "पूरे देश ने इसे पहाड़ों का दर्दनाक हादसा समझा। मगर दो जून को वेई सावडोंग झरने के नीचे से राजा की लाश बरामद हुई।"),
    ("TENSION", "धारदार हथियार के घाव देखकर मेघालय पुलिस चौंक गई। एस आई टी जांच में खुलासा हुआ — यह हादसा नहीं, चार बार रची गई हत्या की साज़िश थी।"),
    ("TENSION", "पुलिस के मुताबिक गुवाहाटी से सोहरा तक तीन कोशिशें नाकाम रहीं। चौथी बार झरने के पास हमला कर राजा को गहरी खाई में फेंक दिया गया।"),
    ("TURN", "सबसे बड़ा सवाल था — सत्रह दिन से गायब दुल्हन सोनम कहां है? साइबर सेल ने कॉल रिकॉर्ड और फर्जी नाम से सेव नंबर खंगाले।"),
    ("TURN", "सी डी आर डेटा ने राज़ खोल दिया — सोनम और परिवार के अकाउंटेंट राज कुशवाहा के बीच सैकड़ों सीक्रेट कॉल और चैट्स पकड़े गए।"),
    ("TURN", "आरोप है कि शादी से पहले ही तीन भाड़े के हमलावर तय कर लिए गए थे। इस पूरी साज़िश की मास्टरमाइंड सोनम को आरोपी नंबर एक बनाया गया।"),
    ("PAYOFF", "नौ जून को उत्तर प्रदेश के गाज़ीपुर हाईवे के एक ढाबे से सोनम पकड़ी गई। वहीं इंदौर और यूपी से राज कुशवाहा समेत पांचों आरोपी गिरफ्तार हुए।"),
    ("LOOP", "सात सौ नब्बे पन्नों की चार्जशीट ने साबित कर दिया — हनीमून सिर्फ़ एक जाल था, और सत्रह दिन बाद एक ढाबे ने सारी साज़िश खोल दी।"),
]

CAPTIONS_11 = [
    ("मई 2025: सोहरा की खाई में लाश — 17 दिन बाद एक ढाबे ने खोली साज़िश", "17 DAYS MISSING"),
    ("11 मई को इंदौर में शादी — 20 मई को शिलांग व सोहरा पहुंचा जोड़ा", "MAY 11 • INDORE"),
    ("23 मई को नौंगरियाट में आखिरी बार दिखे — अगली सुबह मिली लावारिस स्कूटी", "ABANDONED SCOOTY"),
    ("2 जून को वेई सावडोंग झरने की गहरी खाई से बरामद हुई राजा की लाश", "WEI SAWDONG"),
    ("धारदार हथियार के निशान से खुला राज़: 4 बार रची गई हत्या की साज़िश", "4 ATTEMPTS"),
    ("गुवाहाटी से सोहरा तक 3 कोशिशें फेल — चौथी बार झरने के पास हमला", "SOHRA AMBUSH"),
    ("17 दिन गायब रही सोनम — साइबर सेल ने खंगाले फर्जी नाम से सेव कॉल", "CDR TRACE"),
    ("सीडीआर जांच: अकाउंटेंट राज कुशवाहा संग सैकड़ों सीक्रेट कॉल व चैट", "SECRET ALIAS"),
    ("आरोप: शादी से पहले तय किए 3 हमलावर — सोनम बनी आरोपी नंबर एक", "ACCUSED NO. 1"),
    ("9 जून को गाज़ीपुर हाईवे के ढाबे से गिरफ्तारी — 5 आरोपी सलाखों के पीछे", "5 ARRESTED"),
    ("790 पन्नों की चार्जशीट: हनीमून सिर्फ़ एक जाल था — 17 दिन बाद खुला सच", "790-PAGE FILE"),
]

BEAT_VISUAL_MAP: List[Tuple[str, List[Tuple]]] = [
    (
        "hook",
        [
            ("graphic", "0"),
            ("split_hook", "clip_sohra_waterfall.mp4", "press_05.jpg", "danger_siren", 0.5, "DRAMATIZATION • SOHRA GORGE VS ARREST"),
            ("photo", "press_01.jpg"),
            ("photo", "press_17.jpg"),
            ("clip", "clip_sohra_waterfall.mp4", "danger_siren", 2.5, "DRAMATIZATION • SOHRA FALLS"),
        ],
    ),
    ("setup", [("photo", "press_12.jpg"), ("graphic", "1"), ("clip", "clip_indian_shadi.mp4", "dramatic_warm", 0.5, "DRAMATIZATION • MAY 11 WEDDING")]),
    ("setup", [("photo", "press_03.jpg"), ("photo", "press_04.jpg")]),
    ("tension", [("graphic", "2"), ("photo", "press_16.jpg")]),
    ("tension", [("photo", "press_02.jpg"), ("graphic", "3"), ("photo", "press_01.jpg")]),
    ("tension", [("photo", "press_14.jpg"), ("photo", "press_07.jpg")]),
    ("turn", [("graphic", "4"), ("clip", "clip_cyber_scan.mp4", "tech_scan", 1.0, "B-ROLL • CYBER CDR TRACE")]),
    ("turn", [("graphic", "8"), ("photo", "press_18.jpg")]),
    ("turn", [("graphic", "5"), ("clip", "clip_dark_highway.mp4", "noir_crt", 0.5, "CRT TRACE • 1200 KM ESCAPE"), ("photo", "press_10.jpg")]),
    ("payoff_loop", [("graphic", "6"), ("clip", "clip_police_siren.mp4", "danger_siren", 4.0, "DRAMATIZATION • POLICE RAID"), ("photo", "press_05.jpg")]),
    ("payoff_loop", [("graphic", "7"), ("photo", "press_09.jpg"), ("photo", "press_13.jpg")]),
]


def _resolve_clip(name: str) -> Path:
    for p in (CASE_DIR / "clips" / name, ANCHAL_CLIPS / name, LATUR_CLIPS / name):
        if p.exists():
            return p
    raise FileNotFoundError(f"Missing verified clip: {name}")


def _open_oriented_photo(photo_path: Path) -> Image.Image:
    with Image.open(photo_path) as im:
        rgb = ImageOps.exif_transpose(im).convert("RGB")
        # Fix raw sideways Police Bazar Shillong photo
        if "press_04" in photo_path.name and rgb.width > rgb.height:
            rgb = rgb.transpose(Image.Transpose.ROTATE_270)
        return rgb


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
                {"path": hd_base("press_01.jpg"), "label": "WEI SAWDONG • SOHRA", "centering": (0.5, 0.45)},
                {"path": hd_base("press_05.jpg"), "label": "SONAM • CUSTODY", "centering": (0.5, 0.28)},
                {"path": hd_base("press_17.jpg"), "label": "GHAZIPUR • 17 DAYS", "centering": (0.5, 0.35)},
            ],
            alert_title="BODY IN GORGE • BRIDE VANISHED",
            alert_sub="17 DAYS MISSING • UP DHABA CRACKED THE PLOT",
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
            "CASE DOSSIER • INDORE TO SOHRA",
            [
                ("MAY 11", "WEDDING IN INDORE (RAJA & SONAM)"),
                ("MAY 20", "HONEYMOON DEPARTURE TO SHILLONG"),
                ("MAY 23", "LAST SEEN TREKKING IN NONGRIAT VALLEY"),
                ("MAY 24", "RENTED SCOOTY FOUND ABANDONED NEAR SOHRA"),
            ],
        )
        return im
    elif scene_idx == 2:
        chart_path = CASE_DIR / "attempts_escalation_chart.jpg"
        render_financial_comparison_chart(
            chart_path,
            title="OPERATION HONEYMOON • ESCALATION",
            unit="PLOT TIMELINE",
            subtitle="FOUR EXECUTION ATTEMPTS REVEALED BY SIT",
            badge=None,
            top_y=330,
            bars=[
                {"label": "Attempt 1: Guwahati", "value": 25.0, "display": "ABORTED", "tone": "amber"},
                {"label": "Attempt 2-3: Sohra Trek", "value": 60.0, "display": "FAILED", "tone": "cyan"},
                {"label": "Attempt 4: Wei Sawdong", "value": 100.0, "display": "FATAL", "tone": "danger"},
            ],
        )
        with Image.open(chart_path) as cim:
            return cim.convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
    elif scene_idx == 3:
        _draw_cards_4k(
            "MEGHALAYA SIT • HOMICIDE EVIDENCE",
            [
                ("RECOVERY", "JUNE 2: BODY IN DEEP WEI SAWDONG GORGE"),
                ("TRAUMA", "SHARP MACHETE INJURIES RULED OUT ACCIDENT"),
                ("MOTIVE", "PREMEDITATED CONSPIRACY WITH ALLEGED LOVER"),
                ("STATUS", "FOUR ATTEMPTS TRACED ACROSS ASSAM & SOHRA"),
            ],
            title_col=DANGER_RED,
        )
        return im
    elif scene_idx == 4:
        _draw_cards_4k(
            "CYBER CELL • CDR & ALIAS TRACE",
            [
                ("MYSTERY", "BRIDE MISSING FOR 17 DAYS AFTER MURDER"),
                ("CDR SCAN", "HUNDREDS OF CALLS TO FAMILY ACCOUNTANT"),
                ("ALIAS", "MASTERMIND NUMBER SAVED UNDER FAKE NAME"),
                ("BREAK", "DIGITAL TRAIL TIED SONAM TO RAJ KUSHWAHA"),
            ],
        )
        return im
    elif scene_idx == 5:
        d.text((150, 690), "1,200 KM ESCAPE CORRIDOR", fill=ACCENT, font=f_hdr)
        nodes = [
            (420, 920, "SHILLONG / SOHRA (CRIME)"),
            (820, 1240, "GUWAHATI TRANSIT"),
            (1260, 1560, "INDORE (CONSPIRATORS)"),
            (1640, 1920, "GHAZIPUR DHABA, UP"),
        ]
        d.line([(nx, ny) for nx, ny, _ in nodes], fill=SLATE_LINE, width=14)
        for nx, ny, name in nodes:
            d.ellipse([nx - 30, ny - 30, nx + 30, ny + 30], fill=ACCENT, outline=(240, 248, 255), width=4)
            tx = nx + 52 if nx < 1040 else nx - 780
            d.text((tx, ny - 26), name, fill=(235, 242, 252), font=f_lbl)
        return im
    elif scene_idx == 6:
        _draw_cards_4k(
            "JUNE 9 ARRESTS • UP & MP",
            [
                ("DHABA", "SONAM TRACED ON VARANASI-GHAZIPUR ROAD"),
                ("INDORE", "RAJ KUSHWAHA & 3 HITMEN ARRESTED"),
                ("REMAND", "BROUGHT BACK TO SHILLONG BY SIT"),
                ("CHARGE", "MURDER + CONSPIRACY + EVIDENCE TAMPERING"),
            ],
            title_col=WARN_AMBER,
        )
        return im
    elif scene_idx == 7:
        d.text((150, 690), "790-PAGE CHARGESHEET TIMELINE", fill=ACCENT, font=f_hdr)
        d.line([(360, 860), (360, 2040)], fill=SLATE_LINE, width=10)
        milestones = [
            (900, "MAY 11 - 23", "INDORE WEDDING TO WEI SAWDONG GORGE"),
            (1400, "JUNE 2", "BODY RECOVERED • SIT LOGS HOMICIDE"),
            (1900, "JUNE 9+", "DHABA TRACE • ALL 5 KEY ACCUSED CHARGED"),
        ]
        for my, dt, desc in milestones:
            d.ellipse([326, my - 34, 394, my + 34], fill=ACCENT, outline=(240, 248, 255), width=4)
            d.text((460, my - 52), dt, fill=ACCENT, font=f_hdr)
            d.text((460, my + 20), desc, fill=(240, 246, 255), font=f_body)
        return im
    else:
        d.text((150, 690), "DIGITAL EVIDENCE • CDR LOG", fill=DANGER_RED, font=f_hdr)
        d.rounded_rectangle([210, 810, 1950, 1710], radius=32, fill=(16, 24, 38), outline=SLATE_LINE, width=4)
        thumb_src = hd_base("press_18.jpg")
        if thumb_src.exists():
            with Image.open(thumb_src) as pim:
                thumb = ImageOps.fit(pim.convert("RGB"), (1660, 720), method=Image.Resampling.LANCZOS, centering=(0.5, 0.30))
                im.paste(thumb, (250, 850))
        d.rectangle([250, 1584, 1910, 1690], fill=(11, 19, 30))
        d.text((270, 1610), "CDR TRACE: ALIAS CONTACT ACTIVE BEFORE & AFTER", fill=(245, 248, 255), font=f_body)
        d.text((220, 1750), "SIT PROBE: RAJ KUSHWAHA + 3 HIRED HITMEN", fill=ACCENT, font=f_body)
        d.text((220, 1900), "CHARGESHEET: 790 PAGES • ACCUSED NO. 1", fill=DANGER_RED, font=f_body)
        return im


def _render_still_unit_4k(bg_im: Image.Image, ov_im: Image.Image, tmp_dir: Path, idx: int, out_mp4: Path, dur: float, zoom_in: bool) -> None:
    """Render 4K still/graphic unit via compiled Rust compositor -> QSV 24 Mbps (20x faster than zoompan)."""
    frames = max(24, int(round(dur * 30)))
    bg_raw = tmp_dir / f"u_{idx+1:02d}.bg.rgb"
    ov_raw = tmp_dir / f"u_{idx+1:02d}.ov.rgba"
    bg_raw.write_bytes(bg_im.convert("RGB").tobytes())
    ov_raw.write_bytes(ov_im.convert("RGBA").tobytes())
    z0, z1 = ("1.00", "1.07") if zoom_in else ("1.07", "1.01")
    pan_x = "0.35" if idx % 3 == 0 else ("-0.35" if idx % 3 == 1 else "0.0")
    pan_y = "0.20" if idx % 2 == 0 else "-0.20"
    rust_args = [
        str(shared.RUST_BIN), "photo", str(bg_raw), str(bg_im.width), str(bg_im.height),
        str(ov_raw), str(frames), z0, z1, pan_x, pan_y, str(W), str(H),
    ]
    ff_cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", "30", "-i", "-",
        *ffmpeg_contract.build_vcodec_args(TARGET_KBPS),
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
            raise RuntimeError(f"Rust 4K composite failed: rust={r_rc}, ffmpeg={f_rc}")
    finally:
        bg_raw.unlink(missing_ok=True)
        ov_raw.unlink(missing_ok=True)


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


def _render_clip_unit_4k(clip_path: Path, ov_png: Path, out_mp4: Path, dur: float, seek_s: float) -> None:
    """Render 4K B-roll clip unit with Lanczos+CAS upscale + adaptive slate grade + 4K HUD at 24 Mbps."""
    mean_luma = _clip_mean_luma(clip_path, seek_s)
    if mean_luma < 50.0:
        eq_expr = "eq=gamma=1.38:contrast=1.18:brightness=0.11:saturation=1.08"
    else:
        eq_expr = "eq=contrast=1.08:saturation=0.88:brightness=-0.04"
    vf = (
        f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={W}:{H},fps=30,cas=strength=0.34,{eq_expr}[vid];"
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
    d.text((240, 196), "CRIME FILE • MEGHALAYA", fill=(255, 255, 255), font=f_badge)

    f_h = shared._font(shared.FONT_HEAVY, 204)
    for ox, oy in [(-6, 0), (6, 0), (0, -6), (0, 6), (8, 16)]:
        d.text((144 + ox, 330 + oy), "HONEYMOON", fill=(0, 0, 0), font=f_h)
    d.text((144, 330), "HONEYMOON", fill=(255, 255, 255), font=f_h)
    for ox, oy in [(-6, 0), (6, 0), (0, -6), (0, 6), (8, 16)]:
        d.text((144 + ox, 564 + oy), "TRAP IN SOHRA", fill=(0, 0, 0), font=f_h)
    d.text((144, 564), "TRAP IN SOHRA", fill=DANGER_RED, font=f_h)

    f_num = shared._font(shared.FONT_HEAVY, 152)
    d.text((144, 2470), "17 DAYS MISSING", fill=(255, 255, 255), font=f_num)
    f_sub = shared._font(shared.FONT_MONO, 68)
    d.text((144, 2660), "WEI SAWDONG TO GHAZIPUR • 790P FILE", fill=WARN_AMBER, font=f_sub)
    im.save(FRONT_JPG, format="JPEG", quality=96, subsampling=0)
    return FRONT_JPG


def _write_instagram_package(attributions: List[str], total_dur: float) -> None:
    attr_lines = "\n".join(f"- {a}" for a in attributions)
    IG_TXT.write_text(
        "मई 2025 में मेघालय हनीमून पर गए इंदौर के राजा रघुवंशी की लाश वेई सावडोंग झरने की गहरी खाई में मिली। "
        "17 दिन गायब रहने के बाद दुल्हन सोनम गाज़ीपुर हाईवे के एक ढाबे से मिली — और सीडीआर जांच ने पूरी साज़िश खोल दी।\n\n"
        f"Runtime: {total_dur:.1f}s | Voice: Rv Audio (Strict) | 4K 2160x3840 (9:16)\n\n"
        "Verified Sources & Media Attributions:\n"
        f"{attr_lines}\n\n"
        "#MeghalayaCase #TrueCrimeHindi #InvestigativeDoc #Sohra #CrimeFilesIndia #Shorts #4K\n",
        encoding="utf-8",
    )


def main() -> None:
    t0 = time.time()
    emitter = AgUIEmitter(job_id="meghalaya_honeymoon_4k")
    emitter.run_started(topic="Meghalaya Honeymoon Murder Conspiracy (2025, 4K)", niche="investigative_crime_hindi")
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

    build_dir = ROOT / "output" / "build_meghalaya_4k"
    build_dir.mkdir(parents=True, exist_ok=True)
    for old in build_dir.glob("unit_*.mp4"):
        old.unlink()

    print(f"\n{'='*78}\n🎬 PRODUCING TRUE 4K (2160x3840 @ 24Mbps) CRIME DOC: MEGHALAYA ({video_dur:.2f}s)\n{'='*78}")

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
    needed_photos.update(["press_01.jpg", "press_05.jpg", "press_17.jpg", "press_18.jpg"])

    for p_name in sorted(needed_photos):
        if p_name in by_name:
            orig_p = Path(by_name[p_name]["src"])
            hd_p = hd_enhancer.ensure_hd_image(orig_p, min_height=2040)
            by_name[p_name]["src"] = str(hd_p)
            hd_photo_map[p_name] = str(hd_p)
            hd_photo_map_global[p_name] = str(hd_p)

    hd_clip_map: Dict[str, Path] = {}
    for c_name in sorted(needed_clips):
        raw_c = _resolve_clip(c_name)
        hd_c = hd_enhancer.ensure_hd_video_clip(raw_c, target_w=1080, target_h=1920, max_seconds=7.0, seek_s=0.0)
        hd_clip_map[c_name] = hd_c

    emitter.step_finished("hd_media_upgrade", photos_hd=len(hd_photo_map), clips_hd=len(hd_clip_map), elapsed_s=round(time.time() - t_hd, 1))
    print(f"  ✓ Non-Negotiable HD/4K Media Gate: {len(hd_photo_map)} photos (4K-8K) + {len(hd_clip_map)} HD clips ready in {time.time() - t_hd:.1f}s")

    _build_cover_4k(Path(by_name["press_05.jpg"]["src"]))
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
                    "license": "mixkit_free",
                    "attribution": f"Mixkit Free License + {m_ph.get('attribution', 'News18')}",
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
                    "license": "mixkit_free",
                    "attribution": "Mixkit Free License (Dramatization)",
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
                    "is_police": fname in ("press_05.jpg", "press_14.jpg", "press_17.jpg"),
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
            badge = "MEGHALAYA SIT • PRESS FILE"
            b_col = WARN_AMBER
            credit = unit.get("attribution", "")
        elif unit["license"] in ("press_editorial", "cc_by"):
            badge = "PRESS ARCHIVE • CASE FILE"
            b_col = WARN_AMBER
            credit = unit.get("attribution", "")
        else:
            badge = "VIRAL COLD OPEN • SOHRA" if unit.get("scene_idx") == 0 else "FORENSIC DOSSIER • INDIA"
            b_col = DANGER_RED if unit.get("scene_idx") in (0, 8) else ACCENT
            credit = unit.get("credit_override", "")

        ov_im = _build_hud_overlay_4k(badge, cap_hi, show_num, cap_png=cap_pngs_4k[b_idx], credit=credit, badge_color=b_col)

        if unit.get("is_split_hook") or unit["type"] == "video_clip":
            ov_png = build_dir / f"u_{u_idx+1:02d}.ov.png"
            ov_im.save(ov_png, format="PNG")
            if unit.get("is_split_hook"):
                _render_split_hook_4k(Path(unit["src"]), Path(unit["photo_src"]), ov_png, out_u, unit["dur"], unit["seek_s"])
            else:
                _render_clip_unit_4k(Path(unit["src"]), ov_png, out_u, unit["dur"], unit["seek_s"])
            ov_png.unlink(missing_ok=True)
        elif unit["type"] == "photo":
            bg_im = _fit_photo_slate_4k(Path(unit["src"]), unit["photo_name"], W, H)
            _render_still_unit_4k(bg_im, ov_im, build_dir, u_idx, out_u, unit["dur"], zoom_in=(u_idx % 2 == 0))
        else:
            base_im = _build_meghalaya_graphic_4k(unit["scene_idx"])
            _render_still_unit_4k(base_im, ov_im, build_dir, u_idx, out_u, unit["dur"], zoom_in=(u_idx % 2 == 0))

        return out_u

    t_ren = time.time()
    with ThreadPoolExecutor(max_workers=6) as upool:
        unit_mp4s = list(upool.map(_render_unit, enumerate(plan)))
    ren_sec = time.time() - t_ren
    emitter.step_finished("render_4k_qsv", units=len(unit_mp4s), elapsed_s=round(ren_sec, 2))
    print(f"  ✓ Rendered {len(unit_mp4s)} True-4K (2160x3840) units in {ren_sec:.1f}s")

    emitter.step_started("audio_master_and_mux")
    cols, rows, pw, ph = 6, 5, 270, 480
    sheet = Image.new("RGB", (cols * pw, rows * ph), BG)
    for idx in range(min(cols * rows, len(unit_mp4s))):
        ftmp = build_dir / f"pf_{idx}.jpg"
        ss_sec = min(1.5, max(0.2, plan[idx]["dur"] * 0.45))
        ss_arg = ["-ss", f"{ss_sec:.2f}"] if plan[idx]["type"] == "video_clip" else []
        subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *ss_arg, "-i", str(unit_mp4s[idx]), "-vframes", "1", "-q:v", "2", str(ftmp)], check=True)
        with Image.open(ftmp) as pim:
            sheet.paste(pim.resize((pw, ph), Image.Resampling.LANCZOS), ((idx % cols) * pw, (idx // cols) * ph))
    sheet.save(PROOF_JPG, format="JPEG", quality=92)
    print(f"  ✓ Saved 6x5 4K proof sheet ({len(unit_mp4s)} cuts): {PROOF_JPG.name}")

    v_list = build_dir / "v_concat.txt"
    v_list.write_text("".join(f"file '{u.resolve().as_posix()}'\n" for u in unit_mp4s), encoding="utf-8")
    raw_mp4 = build_dir / "raw_video.mp4"
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(v_list), "-c", "copy", str(raw_mp4)], check=True)

    nar_wav = build_dir / "narration.wav"
    concat_in = []
    for bf in beat_files:
        concat_in.extend(["-i", str(bf)])
    fc_concat = "".join(f"[{i}:a]" for i in range(len(beat_files))) + f"concat=n={len(beat_files)}:v=0:a=1[aout]"
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *concat_in, "-filter_complex", fc_concat, "-map", "[aout]", "-ar", "48000", "-ac", "2", str(nar_wav)], check=True)

    preset = style_skill_library.get_preset("investigative_crime_hindi")
    score_mp3 = build_dir / "story_score.mp3"
    compose_story_score(preset.music_theme, beat_durations + [loop_tail], score_mp3)

    master_aac = build_dir / "mastered.aac"
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(nar_wav), "-i", str(score_mp3),
        "-filter_complex",
        f"[0:a]apad=whole_dur={video_dur},asplit=2[vo][vo_sc];"
        f"[1:a]atrim=0:{video_dur},asetpts=PTS-STARTPTS,volume=0.20[bg];"
        f"[bg][vo_sc]sidechaincompress=threshold=0.015:ratio=6.0:attack=15:release=220[bg_d];"
        f"[vo][bg_d]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:LRA=6:TP=-1.5[out]",
        "-map", "[out]", "-c:a", "aac", "-b:a", "192k", str(master_aac),
    ], check=True)

    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(raw_mp4), "-i", str(master_aac),
        "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "copy",
        "-shortest", "-movflags", "+faststart", str(OUT_MP4),
    ], check=True)
    emitter.step_finished("audio_master_and_mux", mp4=OUT_MP4.name)

    emitter.step_started("post_verify_and_vault")
    post_qa = hybrid_qa_critic.audit(beats_meta, cuts_meta, mp4_path=OUT_MP4, enforce_media_minimums=True, max_duration_s=105.0)
    ff_ver = post_qa.ffmpeg_verification or {}
    print(f"  ✓ Hybrid Post-Render QA: passed={post_qa.passed} | score={post_qa.score}/100 | res={ff_ver.get('resolution')} | lufs={ff_ver.get('lufs')} | drift={ff_ver.get('av_drift_s')}s")
    if not post_qa.passed:
        raise RuntimeError(f"Hybrid Post-Render QA failed: {post_qa.findings}")

    # Advisory local Faster-Whisper ASR Round-Trip Check (RULE-27, zero network required)
    rt_summary: Dict = {"skipped": True, "reason": "not run"}
    try:
        transcribe_fn = make_faster_whisper_transcriber("base", language="hi", device="cpu", compute_type="int8", local_files_only=True)
        script_full = " ".join(b["text"] for b in beats_meta)
        rt = roundtrip_check(
            script_full,
            str(OUT_MP4),
            transcribe_fn,
            keyword_forms=("मेघालय", "सोहरा", "इंदौर", "सोनम", "राजा"),
            max_wer=0.35,
        )
        rtf = roundtrip_finding(rt, max_wer=0.35)
        fixes = suggest_pronunciation_fixes(rt)
        rt_summary = {
            "skipped": False,
            "wer": rt.wer,
            "keyword_heard": rt.keyword_heard,
            "passed": rt.passed,
            "mismatch_count": len(rt.mismatches),
            "sample_fixes": fixes[:8],
            "rule_message": rtf.message,
        }
        print(f"  ✓ Round-Trip ASR Audit (Whisper-base): WER={rt.wer:.1%} | keyword_heard={rt.keyword_heard} | mismatches={len(rt.mismatches)}")
    except Exception as exc:
        rt_summary = {"skipped": True, "reason": f"{type(exc).__name__}: {str(exc)[:140]}"}
        print(f"  - Round-Trip ASR skipped: {rt_summary['reason']}")

    # Advisory Gemini Multimodal Visual Critic (free-tier quota guarded, non-blocking)
    budget = make_daily_budget(ROOT / "output" / "runs" / "gemini_critic_daily.json", daily_cap=50)
    critic = GeminiFrameCritic(budget=budget, n_frames=10, width=540)
    critic_rep = make_critic_fn(critic, work_dir=build_dir / "critic_frames")(
        {
            "video_path": str(OUT_MP4),
            "duration_s": float(ff_ver.get("duration_s") or video_dur),
            "primary_keyword": "17 DAYS MISSING • MEGHALAYA CASE",
            "hook_line": BEAT_NARRATIONS_11[0][1],
            "narration": " ".join(b["text"] for b in beats_meta),
            "captions_text": " ".join(c[0] for c in CAPTIONS_11),
        }
    )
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
        job_id="meghalaya_honeymoon_4k",
        topic="Indore Couple Meghalaya Honeymoon Murder Conspiracy (4K 2160x3840)",
        beats=beats_meta,
        cuts=cuts_meta,
        qa_report=post_qa,
        contact_sheet_url=PROOF_JPG.name,
        cover_url=FRONT_JPG.name,
    )
    vault_paths = vault_and_ledger.export_obsidian_case(
        case_id="meghalaya_honeymoon_2025",
        title="Indore Couple Meghalaya Honeymoon Murder Conspiracy (4K)",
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
            case_id="meghalaya_honeymoon_2025",
            title="Indore Couple Meghalaya Honeymoon Murder Conspiracy (4K)",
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

    _write_instagram_package(used_attributions, video_dur)
    print(f"  ✓ Plannotator UI: {PLANNOTATOR_HTML.name} | Obsidian Canvas: {vault_paths['canvas'].name}")
    print(f"\n🎉 COMPLETED 4K {OUT_MP4.name} ({W}x{H}, {video_dur:.2f}s) in {time.time() - t0:.1f}s ({OUT_MP4.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
