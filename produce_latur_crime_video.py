"""
produce_latur_crime_video.py — Viral True-Crime Documentary (Latur ₹1Cr Plot)
=============================================================================
Case: Latur Burnt Car & ₹1 Crore Fake-Death Insurance Murder Plot (Dec 2025, Maharashtra)
Applies true-crime-doc-mastery + investigative_crime_hindi preset:
- Reverse-chronological Cold Open hook ("Dead man texts his friend after burnt car")
- Audio-locked 98.75s timeline (97.30s narration + 1.45s loop <= 105s limit)
- 13 unique verified reporting-channel photos + 9 bespoke FIR/Cyber/Map/SMS UI graphics
  + 4 atmospheric emotion B-roll video clips (26 cuts total, <= 4.86s/cut)
- Dark A-minor investigative_crime score + single-pass Rust compositor -> h264_qsv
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
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from short_video_pipeline.ag_ui_events import AgUIEmitter
from short_video_pipeline.audio.story_score_composer import compose_story_score
from short_video_pipeline.design_system import (
    ensure_safe_currency,
    render_financial_comparison_chart,
    sanitize_ascii_tag,
)
from short_video_pipeline.ffmpeg_contract import ffmpeg_contract
from short_video_pipeline.hd_media_enhancer import hd_enhancer
from short_video_pipeline.hybrid_qa_critic import hybrid_qa_critic
from short_video_pipeline.plannotator import plannotator
from short_video_pipeline.shot_plan_validator import validate_mix
from short_video_pipeline.storyline_studio import style_skill_library
from short_video_pipeline.vault_and_ledger import LedgerEntry, vault_and_ledger
from short_video_pipeline.viral_hook_studio import (
    allocate_hook_cut_durations,
    build_multi_photo_collage_board,
    render_split_screen_hook_unit,
)

W, H = 1080, 1920
BG_W, BG_H = 1280, 2276
BG = (11, 19, 30)
ACCENT = (56, 189, 248)
WARN_AMBER = (245, 158, 11)
DANGER_RED = (239, 68, 68)
SLATE_LINE = (42, 60, 82)

FONT_DEV_BOLD = "C:/Windows/Fonts/Nirmala.ttc"
FONT_SANS_BOLD = "C:/Windows/Fonts/segoeuib.ttf"
FONT_HEAVY = "C:/Windows/Fonts/impact.ttf"
FONT_MONO = "C:/Windows/Fonts/consolab.ttf"

CASE_DIR = ROOT / "assets" / "crime_latur_fake_death"
ANCHAL_CLIPS = ROOT / "assets" / "crime_anchal" / "clips"
OUT_MP4 = ROOT / "Latur_1Cr_FakeDeath_Forensic_Case_Master.mp4"
FRONT_JPG = ROOT / "Latur_1Cr_FakeDeath_Front.jpg"
PROOF_JPG = ROOT / "Latur_1Cr_FakeDeath_Proof.jpg"
IG_TXT = ROOT / "Latur_1Cr_FakeDeath_Forensic_Case_Master_instagram_post.txt"
PLANNOTATOR_HTML = ROOT / "Latur_1Cr_FakeDeath_Plannotator.html"
RUST_BIN = ROOT / "short_video_pipeline" / "rust_compositor" / "rust_compositor.exe"
hd_photo_map_global: Dict[str, str] = {}

BEAT_NARRATIONS_11 = [
    ("HOOK", "दिसंबर 2025, लातूर की सुनसान सड़क पर एक कार जली मिली। अंदर लाश और कड़ा — तभी मुर्दे ने एक मैसेज भेजा।"),
    ("SETUP", "औसा रोड पर कार के नंबर से पहचान हुई — फाइनेंस कर्मी गणेश चव्हाण की। सबने इसे दर्दनाक हादसा माना।"),
    ("SETUP", "लेकिन पुलिस जांच में कहानी पलट गई — गणेश पर सत्तावन लाख रुपये का भारी कर्ज़ था।"),
    ("TENSION", "पुलिस के मुताबिक, उसने मौत का नाटक रचा — ताकि परिवार को ₹1 करोड़ टर्म इंश्योरेंस मिल सके।"),
    ("TENSION", "आरोप है कि उसने राहगीर गोविंद यादव को लिफ्ट दी — कथित हत्या की, और कार में अपना कड़ा रख दिया।"),
    ("TENSION", "फिर कार को आग लगा दी — ताकि जली लाश को पुलिस और परिवार उसी का शरीर समझ लें।"),
    ("TURN", "मगर लातूर पुलिस को सबूतों पर शक हुआ — साइबर सेल जांच में एक चौंकाने वाला सुराग मिला।"),
    ("TURN", "अपनी मौत के बाद गणेश जिंदा था — और नए गुप्त नंबर से महिला मित्र को मैसेज भेज रहा था।"),
    ("TURN", "यही गलती भारी पड़ी — पुलिस ने लाइव लोकेशन कोल्हापुर से विजयदुर्ग तक ट्रेस की।"),
    ("PAYOFF", "चौबीस घंटे में पुलिस ने गणेश को जिंदा गिरफ्तार किया — और उसने पूरी साज़िश कबूल की।"),
    ("LOOP", "आग ने सबूत मिटाने की कोशिश की — लेकिन एक गुप्त मैसेज ने ₹1 करोड़ का खेल खोल दिया — और मुर्दा जिंदा पकड़ा गया।"),
]

CAPTIONS_11 = [
    ("दिसंबर 2025: लातूर में जली कार व कड़ा — तभी 'मुर्दे' ने भेजा मैसेज", "DEAD MAN'S SMS"),
    ("औसा के वानवाड़ा रोड पर पहचान: फाइनेंस कर्मी गणेश चव्हाण", "AUSA • LATUR"),
    ("लातूर पुलिस जांच में खुला राज़: गणेश पर था 57 लाख का भारी कर्ज़", "RS 57L DEBT"),
    ("पुलिस दावा: 1 करोड़ टर्म इंश्योरेंस के लिए रची मौत की साज़िश", "RS 1 CRORE PLOT"),
    ("आरोप: राहगीर गोविंद यादव की हत्या कर कार में अपना कड़ा रखा", "STAGED SCENE"),
    ("फिर कार को आग लगा दी — ताकि लाश को उसी का शरीर समझा जाए", "BURNT CAR"),
    ("लातूर पुलिस व साइबर सेल को मौके के सबूतों पर गहरा शक हुआ", "CYBER TRACE"),
    ("'मौत' के बाद भी जिंदा था गणेश — नए नंबर से भेज रहा था मैसेज", "SECRET SIM"),
    ("महाराष्ट्र पुलिस ने लोकेशन कोल्हापुर से विजयदुर्ग तक ट्रैक की", "24-HR CHASE"),
    ("24 घंटे में लातूर पुलिस ने गणेश चव्हाण को जिंदा गिरफ्तार किया", "ARRESTED ALIVE"),
    ("एक गुप्त टेक्स्ट मैसेज ने खोल दी 1 करोड़ की पूरी साज़िश", "CASE CRACKED"),
]

# 28-cut beat-locked storyboard: Beat 1 opens with rapid 3-stage 0-5s viral hook
# (Multi-Photo Detective Collage -> Top/Bottom Live Split-Screen -> Press Shock Zoom)
BEAT_VISUAL_MAP: List[Tuple[str, List[Tuple]]] = [
    (
        "hook",
        [
            ("graphic", "0"),
            ("split_hook", "clip_fire_car.mp4", "press_12.jpg", "danger_siren", 0.5, "DRAMATIZATION • LIVE FIRE VS ACCUSED"),
            ("photo", "press_01.jpg"),
            ("photo", "press_14.jpg"),
            ("clip", "clip_fire_car.mp4", "danger_siren", 1.2, "DRAMATIZATION • CAR FIRE"),
        ],
    ),
    ("setup", [("photo", "press_03.jpg"), ("graphic", "1"), ("photo", "press_13.jpg")]),
    ("setup", [("photo", "press_10.jpg"), ("photo", "press_07.jpg")]),
    ("tension", [("graphic", "2"), ("photo", "press_08.jpg")]),
    ("tension", [("photo", "press_05.jpg"), ("graphic", "3")]),
    ("tension", [("photo", "press_04.jpg"), ("photo", "press_02.jpg")]),
    ("turn", [("graphic", "4"), ("clip", "clip_cyber_scan.mp4", "tech_scan", 1.0, "B-ROLL • CYBER CELL")]),
    ("turn", [("graphic", "8"), ("photo", "press_12.jpg")]),
    ("turn", [("graphic", "5"), ("clip", "clip_dark_highway.mp4", "noir_crt", 0.5, "CRT TRACE • ESCAPE ROUTE"), ("photo", "press_09.jpg")]),
    ("payoff_loop", [("graphic", "6"), ("clip", "clip_police_siren.mp4", "danger_siren", 2.0, "DRAMATIZATION • POLICE RAID"), ("photo", "press_06.jpg")]),
    ("payoff_loop", [("graphic", "7"), ("photo", "press_15.jpg"), ("photo", "ov_05.jpg")]),
]


def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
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


def _fit_photo_slate(photo_path: Path, target_w: int = W, target_h: int = H) -> Image.Image:
    with Image.open(photo_path) as im:
        rgb = ImageOps.exif_transpose(im).convert("RGB")
        # Crop bottom TV/news headline banner off ABP/Marathi vertical news captures
        if photo_path.name in ("press_13.jpg", "press_14.jpg"):
            rgb = rgb.crop((0, 0, rgb.width, int(rgb.height * 0.72)))
        fitted = ImageOps.fit(rgb, (target_w, target_h), method=Image.Resampling.LANCZOS, centering=(0.5, 0.38))
    arr = np.array(fitted, dtype=np.float32)
    y = np.linspace(0.0, 1.0, target_h, dtype=np.float32)[:, None]
    x = np.linspace(0.0, 1.0, target_w, dtype=np.float32)[None, :]
    dist = np.sqrt(((x - 0.5) * 1.05) ** 2 + ((y - 0.40) * 0.95) ** 2)
    vig = np.clip((dist - 0.36) / 0.55, 0.0, 1.0) ** 1.7
    scrim = np.maximum(vig * 0.50, np.clip((y - 0.56) / 0.38, 0.0, 1.0) * 0.86)
    scrim = np.maximum(scrim, np.clip((0.18 - y) / 0.18, 0.0, 1.0) * 0.62)
    bg_arr = np.array(BG, dtype=np.float32)[None, None, :]
    arr = arr * (1.0 - scrim[:, :, None]) + bg_arr * scrim[:, :, None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def _build_hud_overlay_rgba(badge: str, caption_hi: str, big_num: str | None, credit: str = "", badge_color=ACCENT) -> Image.Image:
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    f_b = _font(FONT_SANS_BOLD, 22)
    safe_badge = ensure_safe_currency(sanitize_ascii_tag(badge).upper(), f_b)
    tb = d.textbbox((0, 0), safe_badge, font=f_b)
    bw = min(920, (tb[2] - tb[0]) + 66)
    col_rgba = (*badge_color, 255)
    d.rounded_rectangle([70, 90, 70 + bw, 138], radius=14, fill=(11, 19, 30, 232), outline=col_rgba, width=2)
    d.ellipse([90, 107, 104, 121], fill=col_rgba)
    d.text((118, 101), safe_badge, fill=(245, 248, 255, 255), font=f_b)

    if big_num:
        f_num = _font(FONT_HEAVY, 82)
        safe_num = ensure_safe_currency(sanitize_ascii_tag(big_num), f_num)
        for ox, oy in [(-3, 0), (3, 0), (0, -3), (0, 3), (4, 6)]:
            d.text((75 + ox, 168 + oy), safe_num, fill=(0, 0, 0, 225), font=f_num)
        d.text((75, 168), safe_num, fill=col_rgba, font=f_num)

    f_hi = _font(FONT_DEV_BOLD, 48)
    words = caption_hi.split()
    lines, cur = [], ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if d.textbbox((0, 0), cand, font=f_hi)[2] <= 830:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    lines = lines[:3]

    card_h = max(116, len(lines) * 62 + 44)
    cy = 1215
    d.rounded_rectangle([75, cy, 955, cy + card_h], radius=20, fill=(11, 19, 30, 234), outline=col_rgba, width=3)
    ty = cy + 20
    for ln in lines:
        d.text((102, ty), ln, fill=(255, 255, 255, 255), font=f_hi)
        ty += 62

    if credit:
        f_cr = _font(FONT_MONO, 17)
        cr_y = min(1455, cy + card_h + 14)
        cr_txt = f"SOURCE: {credit[:62]}"
        cr_b = d.textbbox((0, 0), cr_txt, font=f_cr)
        cr_w = min(870, (cr_b[2] - cr_b[0]) + 22)
        d.rounded_rectangle([75, cr_y - 4, 75 + cr_w, cr_y + 24], radius=7, fill=(11, 19, 30, 215))
        d.text((86, cr_y), cr_txt, fill=(225, 236, 250, 250), font=f_cr)
    return ov


def _draw_four_cards(d: ImageDraw.ImageDraw, title: str, items: List[Tuple[str, str]], title_col=ACCENT) -> None:
    f_hdr = _font(FONT_MONO, 26)
    f_lbl = _font(FONT_MONO, 24)
    d.text((75, 345), title, fill=title_col, font=f_hdr)
    for i, (num, txt) in enumerate(items):
        y0 = 420 + i * 165
        d.rounded_rectangle([80, y0, 980, y0 + 125], radius=16, fill=(17, 28, 44), outline=SLATE_LINE, width=3)
        d.text((112, y0 + 44), f"[{num}] {txt}", fill=(242, 247, 255), font=f_lbl)


def _draw_dossier_box(
    d: ImageDraw.ImageDraw,
    hdr: str,
    title: str,
    line1: str,
    line2: str,
    hdr_col=WARN_AMBER,
    line2_col=WARN_AMBER,
) -> None:
    f_hdr = _font(FONT_MONO, 26)
    f_big = _font(FONT_HEAVY, 50)
    f_lbl = _font(FONT_MONO, 24)
    d.text((75, 345), hdr, fill=hdr_col, font=f_hdr)
    d.rounded_rectangle([85, 420, 995, 680], radius=20, fill=(17, 28, 44), outline=hdr_col, width=3)
    d.text((118, 465), title, fill=(255, 255, 255), font=f_big)
    d.text((118, 556), line1, fill=(224, 234, 248), font=f_lbl)
    d.text((118, 608), line2, fill=line2_col, font=f_lbl)
    d.rounded_rectangle([85, 760, 995, 780], radius=8, fill=SLATE_LINE)


def _build_static_graphic_base(scene_idx: int) -> Tuple[Image.Image, int]:
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    for gx in range(0, W, 120):
        d.line([(gx, 220), (gx, 1170)], fill=(19, 30, 46), width=1)
    for gy in range(220, 1180, 120):
        d.line([(0, gy), (W, gy)], fill=(19, 30, 46), width=1)

    f_hdr = _font(FONT_MONO, 26)
    f_lbl = _font(FONT_MONO, 26)

    if scene_idx == 0:
        collage_path = CASE_DIR / "hook_multi_photo_collage.jpg"
        hd_base = lambda fn: Path(hd_photo_map_global.get(fn) or (CASE_DIR / "press_photos" / fn))
        build_multi_photo_collage_board(
            collage_path,
            photos=[
                {"path": hd_base("press_01.jpg"), "label": "BURNT CAR • AUSA", "centering": (0.5, 0.45)},
                {"path": hd_base("press_03.jpg"), "label": "GANESH CHAVAN", "centering": (0.5, 0.25)},
                {"path": hd_base("press_04.jpg"), "label": "KADA & EVIDENCE", "centering": (0.5, 0.35)},
            ],
            alert_title="DEAD MAN SENT A SECRET TEXT",
            alert_sub="02:14 AM • ALTERNATE SIM EXPOSED FAKE DEATH",
            canvas_w=W,
            canvas_h=H,
        )
        with Image.open(collage_path) as cim:
            return cim.convert("RGB"), 1
    elif scene_idx == 1:
        _draw_four_cards(
            d,
            "INITIAL INCIDENT LOG • AUSA ROAD",
            [
                ("SITE", "VANAVADA–AUSA ROAD, LATUR (MAHARASHTRA)"),
                ("CAR", "TRACED TO GANESH GOPINATH CHAVAN (35)"),
                ("CLUE", "PERSONAL METAL KADA PLANTED AT SCENE"),
                ("INITIAL", "LOGGED AS TRAGIC BURNT-VEHICLE DEATH"),
            ],
        )
        return im, 1
    elif scene_idx == 2:
        chart_path = CASE_DIR / "financial_motive_chart.jpg"
        render_financial_comparison_chart(
            chart_path,
            title="FINANCIAL MOTIVE TRACE",
            unit="LAKH RUPEES",
            subtitle="DEBT PRESSURE VS POLICY PAYOUT",
            badge=None,
            top_y=330,
            bars=[
                {"label": "Accused Loan Debt", "value": 57.0, "display": "RS 57L", "tone": "amber"},
                {"label": "Term Insurance Plot", "value": 100.0, "display": "RS 100L", "tone": "danger"},
                {"label": "Gap / Net Motive", "value": 43.0, "display": "+RS 43L", "tone": "cyan"},
            ],
        )
        with Image.open(chart_path) as cim:
            return cim.convert("RGB"), 1
    elif scene_idx == 3:
        _draw_four_cards(
            d,
            "STAGED MURDER ALLEGATION • FIR",
            [
                ("VICTIM", "GOVIND YADAV / RAWTE (HITCHHIKER)"),
                ("TRAP", "TRAPPED INSIDE ACCUSED'S OWN VEHICLE"),
                ("FIRE", "CAR SET ABLAZE ON DESERTED STRETCH"),
                ("STATUS", "PREMEDITATED MURDER & FRAUD PROBE"),
            ],
            title_col=DANGER_RED,
        )
        return im, 1
    elif scene_idx == 4:
        _draw_four_cards(
            d,
            "LATUR POLICE CYBER CELL • TRACE",
            [
                ("DOUBT", "SCENE INCONSISTENCIES SPOTTED BY POLICE"),
                ("SCAN", "CALL DETAIL & TOWER DUMP CORRELATION"),
                ("ALERT", "POST-FIRE ACTIVITY FROM NEW SECRET SIM"),
                ("BREAK", "'DEAD' MAN CAUGHT TEXTING FEMALE FRIEND"),
            ],
        )
        return im, 1
    elif scene_idx == 5:
        d.text((75, 345), "24-HOUR DIGITAL CHASE (MAHARASHTRA)", fill=ACCENT, font=f_hdr)
        nodes = [
            (210, 460, "AUSA, LATUR (CAR FIRE)"),
            (410, 620, "SECRET SIM PING"),
            (630, 780, "KOLHAPUR TRANSIT"),
            (820, 960, "VIJAYDURG, SINDHUDURG"),
        ]
        d.line([(nx, ny) for nx, ny, _ in nodes], fill=SLATE_LINE, width=8)
        for nx, ny, name in nodes:
            d.ellipse([nx - 16, ny - 16, nx + 16, ny + 16], fill=SLATE_LINE, outline=(140, 160, 185), width=2)
            tx = nx + 28 if nx < 520 else nx - 380
            d.text((tx, ny - 14), name, fill=(235, 242, 252), font=f_lbl)
        return im, 0
    elif scene_idx == 6:
        _draw_four_cards(
            d,
            "24-HOUR ARREST • SINDHUDURG",
            [
                ("TRACK", "MAHARASHTRA POLICE CYBER GEOLOCATION"),
                ("ARREST", "GANESH CHAVAN CAUGHT ALIVE IN VIJAYDURG"),
                ("POLICE", "SP OFFICE LATUR CONFIRMED CONFESSION"),
                ("CHARGE", "MURDER + RS 1 CR INSURANCE CONSPIRACY"),
            ],
            title_col=WARN_AMBER,
        )
        return im, 1
    elif scene_idx == 7:
        d.text((75, 345), "FAKE-DEATH PLOT TIMELINE", fill=ACCENT, font=f_hdr)
        d.line([(180, 430), (180, 1020)], fill=SLATE_LINE, width=6)
        milestones = [
            (450, "BURNT CAR", "AUSA ROAD FIRE • KADA PLANTED"),
            (700, "SECRET SMS", "POST-FIRE TEXT EXPOSED HE WAS ALIVE"),
            (950, "24 HRS LATER", "LATUR POLICE ARRESTED HIM IN VIJAYDURG"),
        ]
        for my, dt, desc in milestones:
            d.ellipse([162, my - 18, 198, my + 18], fill=SLATE_LINE, outline=(180, 195, 215), width=2)
            d.text((230, my - 26), dt, fill=ACCENT, font=f_hdr)
            d.text((230, my + 10), desc, fill=(240, 246, 255), font=_font(FONT_MONO, 24))
        return im, 3
    else:
        # Nexpo / LEMMiNO style Simulated Post-Mortem Secret SMS UI Card
        d.text((75, 345), "DIGITAL EVIDENCE • POST-MORTEM SMS", fill=DANGER_RED, font=f_hdr)
        d.rounded_rectangle([105, 405, 975, 855], radius=16, fill=(16, 24, 38), outline=SLATE_LINE, width=2)
        thumb_src = Path(hd_photo_map_global.get("press_12.jpg") or (CASE_DIR / "press_photos" / "press_12.jpg"))
        if thumb_src.exists():
            with Image.open(thumb_src) as pim:
                thumb = ImageOps.fit(pim.convert("RGB"), (830, 360), method=Image.Resampling.LANCZOS, centering=(0.5, 0.35))
                im.paste(thumb, (125, 425))
        d.rectangle([125, 792, 955, 845], fill=(11, 19, 30))
        d.text((135, 804), "MSG LOG: ALTERNATE SIM ACTIVE AFTER CAR FIRE", fill=(245, 248, 255), font=_font(FONT_MONO, 22))
        d.text((110, 875), "CYBER CELL TRACE: RECIPIENT FEMALE FRIEND", fill=ACCENT, font=_font(FONT_MONO, 22))
        d.text((110, 950), "SIGNAL LOCKED -> KOLHAPUR TO VIJAYDURG", fill=DANGER_RED, font=_font(FONT_MONO, 22))
        return im, 4


def _pipe_rust_to_qsv(rust_args: List[str], out_mp4: Path, fps: int = 30) -> None:
    ff_cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
        *ffmpeg_contract.build_vcodec_args(8500),
        str(out_mp4),
    ]
    rust_proc = subprocess.Popen([str(RUST_BIN), *rust_args], stdout=subprocess.PIPE)
    ff_proc = subprocess.Popen(ff_cmd, stdin=rust_proc.stdout)
    assert rust_proc.stdout is not None
    rust_proc.stdout.close()
    ff_rc = ff_proc.wait()
    r_rc = rust_proc.wait()
    if ff_rc != 0 or r_rc != 0:
        raise RuntimeError(f"Rust->FFmpeg failed: rust_rc={r_rc}, ff_rc={ff_rc}")


def _pipe_clip_through_rust_to_qsv(
    clip_path: Path,
    emotion: str,
    ov_raw: Path,
    frames: int,
    seek_s: float,
    out_mp4: Path,
) -> None:
    dec_cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-stream_loop", "-1", "-ss", f"{seek_s:.2f}", "-i", str(clip_path),
        "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30",
        "-frames:v", str(frames), "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ]
    rust_cmd = [str(RUST_BIN), "clip", str(ov_raw), emotion, str(frames)]
    enc_cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", "30", "-i", "-",
        *ffmpeg_contract.build_vcodec_args(8500),
        str(out_mp4),
    ]
    p_dec = subprocess.Popen(dec_cmd, stdout=subprocess.PIPE)
    p_rust = subprocess.Popen(rust_cmd, stdin=p_dec.stdout, stdout=subprocess.PIPE)
    p_enc = subprocess.Popen(enc_cmd, stdin=p_rust.stdout)
    assert p_dec.stdout is not None and p_rust.stdout is not None
    p_dec.stdout.close()
    p_rust.stdout.close()
    rc_e = p_enc.wait()
    rc_r = p_rust.wait()
    rc_d = p_dec.wait()
    if rc_e != 0 or rc_r != 0 or rc_d != 0:
        raise RuntimeError(f"Clip pipeline failed: dec={rc_d}, rust={rc_r}, enc={rc_e}")


def _build_cover(hero_photo_path: Path) -> Path:
    im = _fit_photo_slate(hero_photo_path, W, H)
    d = ImageDraw.Draw(im)
    f_badge = _font(FONT_SANS_BOLD, 22)
    d.rounded_rectangle([72, 86, 440, 134], radius=22, fill=BG, outline=DANGER_RED, width=2)
    d.ellipse([92, 103, 106, 117], fill=DANGER_RED)
    d.text((120, 98), "CRIME FILE • MAHARASHTRA", fill=(255, 255, 255), font=f_badge)

    f_h = _font(FONT_HEAVY, 104)
    for ox, oy in [(-3, 0), (3, 0), (0, -3), (0, 3), (4, 8)]:
        d.text((72 + ox, 165 + oy), "DEAD MAN", fill=(0, 0, 0), font=f_h)
    d.text((72, 165), "DEAD MAN", fill=(255, 255, 255), font=f_h)
    for ox, oy in [(-3, 0), (3, 0), (0, -3), (0, 3), (4, 8)]:
        d.text((72 + ox, 282 + oy), "SENT A TEXT", fill=(0, 0, 0), font=f_h)
    d.text((72, 282), "SENT A TEXT", fill=DANGER_RED, font=f_h)

    f_num = _font(FONT_HEAVY, 78)
    d.text((72, 1235), "RS 1 CRORE CAR PLOT", fill=(255, 255, 255), font=f_num)
    f_sub = _font(FONT_MONO, 35)
    d.text((72, 1330), "LATUR TO VIJAYDURG • ARRESTED IN 24H", fill=WARN_AMBER, font=f_sub)
    im.save(FRONT_JPG, format="JPEG", quality=96)
    return FRONT_JPG


def _write_instagram_package(attributions: List[str], total_dur: float) -> None:
    attr_block = "; ".join(attributions)
    content = f"""======================================================================
📲 INSTAGRAM REELS READY-TO-POST PACKAGE: LATUR ₹1 CRORE FAKE-DEATH PLOT
======================================================================

📌 HOOK / OPENING SUMMARY ({total_dur:.1f}s COMPLETE STORY):
In December 2025, a burnt car with charred remains and a metal bracelet ('kada') on a deserted Latur road convinced everyone that finance worker Ganesh Chavan had died—until the "dead man" messaged a female friend from a secret phone number, triggering a 24-hour cyber chase across Maharashtra.

----------------------------------------------------------------------
📝 FULL INSTAGRAM CAPTION (COPY & PASTE):
----------------------------------------------------------------------
A burnt car. A metal bracelet. And a ₹1 crore life insurance policy. Everyone thought 35-year-old Ganesh Chavan had died in the fire—until Latur Police noticed one secret SMS that shattered the entire plot.

Timeline reported across Times of India, India Today, ThePrint, Gulf News, Free Press Journal, Deccan Herald, India TV, and News18 Marathi (Dec 2025):

🔹 Burnt Car Scene: On the Vanavada–Ausa road in Latur, Maharashtra, police recovered a burnt vehicle with charred remains and Chavan's metal 'kada' left at the scene.
🔹 The ₹1 Cr Motive: Investigators found Chavan carried roughly ₹57 lakh in debt. Police say he allegedly hatched a plot to fake his own death for a ₹1 crore term insurance payout.
🔹 The Alleged Victim: Police allege Chavan picked up an intoxicated stranger, Govind Yadav/Rawte, killed him, placed his own bracelet inside the car, and set the vehicle ablaze.
🔹 24-Hour Digital Trace: Latur Police's cyber probe detected post-fire texts from an alternate number sent to a female friend—tracking Chavan from Kolhapur to Vijaydurg (Sindhudurg) and arresting him alive within 24 hours.

📊 CLAIM PLOT: ₹1 CRORE INSURANCE
📊 DEBT LOAD: ~₹57 LAKH
📊 ARREST: WITHIN 24 HRS (VIJAYDURG)

Reporting Channels & Media Courtesy:
{attr_block}; dramatized car-fire/siren B-roll labeled on-screen as DRAMATIZATION (Mixkit Free License); custom FIR, Cyber-Trace SMS & Maharashtra escape map schematics.

#LaturCase #TrueCrimeIndia #MaharashtraPolice #DigitalForensics #FakeDeathPlot #CrimeDocumentary

----------------------------------------------------------------------
💬 PINNED FIRST COMMENT:
----------------------------------------------------------------------
Journalistic note: Facts summarized from December 2025 reporting across PTI, India Today, Times of India, ThePrint, Gulf News, Free Press Journal, and News18 Marathi; judicial proceedings follow under law. Dramatized B-roll sequences are labeled DRAMATIZATION on screen.

----------------------------------------------------------------------
⚡ SHORT CAPTION (YOUTUBE SHORTS / REELS):
----------------------------------------------------------------------
He burnt his own car to fake his death for ₹1 crore insurance—until one secret text message after the fire let Latur Police track and arrest him alive within 24 hours.

#TrueCrimeIndia #Latur #CrimeMystery #Forensics #Reels

======================================================================
⏰ SUGGESTED POSTING WINDOW: 18:00 - 21:00
🎵 AUDIO MASTERY: Original Audio • Mastered at -14.0 LUFS ({total_dur:.1f}s)
======================================================================
"""
    IG_TXT.write_text(content, encoding="utf-8")


def _resolve_clip(fname: str) -> Path:
    p1 = CASE_DIR / "clips" / fname
    if p1.exists():
        return p1
    return ANCHAL_CLIPS / fname


def main():
    if not RUST_BIN.exists():
        raise FileNotFoundError(f"Rust compositor missing: {RUST_BIN}")

    t0 = time.time()
    emitter = AgUIEmitter("latur_1cr_v2")
    emitter.run_started("Latur Rs 1 Crore Fake-Death Murder Case (Dec 2025)", niche="investigative_crime_hindi")
    emitter.step_started("prepare_assets")

    press_manifest = json.loads((CASE_DIR / "press_manifest.json").read_text(encoding="utf-8"))
    by_name = {Path(m["src"]).name: m for m in press_manifest if Path(m["src"]).exists()}
    ov_gavel = ROOT / "assets" / "crime_anchal" / "pd_photos" / "ov_05.jpg"
    if ov_gavel.exists():
        by_name["ov_05.jpg"] = {"src": str(ov_gavel), "license": "cc0", "license_raw": "CC0", "artist": "Joe Gratz", "attribution": ""}

    beat_files = sorted((CASE_DIR / "audio").glob("beat_*.mp3"))
    beat_durations = [_probe_duration(bf) for bf in beat_files]
    total_narration = sum(beat_durations)
    loop_tail = 1.45
    video_dur = round(min(105.0, total_narration + loop_tail), 2)
    if total_narration > 104.5:
        raise RuntimeError(f"Narration ({total_narration:.2f}s) exceeds 105s cap!")

    build_dir = ROOT / "output" / "build_latur"
    build_dir.mkdir(parents=True, exist_ok=True)
    for old in build_dir.glob("unit_*.mp4"):
        old.unlink()

    print(f"\n{'='*78}\n🎬 PRODUCING VIRAL CRIME DOC (UPGRADED PIPELINE): LATUR ₹1 CRORE PLOT ({video_dur:.2f}s)\n{'='*78}")

    # Non-negotiable HD Media Pipeline: upgrade all used press photos & B-roll clips to true 9:16 HD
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
    needed_photos.update(["press_01.jpg", "press_03.jpg", "press_04.jpg"])

    for p_name in sorted(needed_photos):
        if p_name in by_name:
            orig_p = Path(by_name[p_name]["src"])
            src_for_sr = orig_p
            # Strip bottom Marathi headline ticker before Real-ESRGAN upscaling on ABP captures
            if p_name in ("press_13.jpg", "press_14.jpg"):
                clean_p = CASE_DIR / "hd_prep" / f"{orig_p.stem}_clean.jpg"
                clean_p.parent.mkdir(parents=True, exist_ok=True)
                with Image.open(orig_p) as im_abp:
                    rgb_abp = ImageOps.exif_transpose(im_abp).convert("RGB")
                    rgb_abp.crop((0, 0, rgb_abp.width, int(rgb_abp.height * 0.72))).save(clean_p, quality=96)
                src_for_sr = clean_p
            hd_p = hd_enhancer.ensure_hd_image(src_for_sr, min_height=2040)
            by_name[p_name]["src"] = str(hd_p)
            hd_photo_map[p_name] = str(hd_p)
            hd_photo_map_global[p_name] = str(hd_p)

    hd_clip_map: Dict[str, Path] = {}
    for c_name in sorted(needed_clips):
        raw_c = _resolve_clip(c_name)
        hd_c = hd_enhancer.ensure_hd_video_clip(raw_c, target_w=W, target_h=H, max_seconds=7.0, seek_s=0.0)
        hd_clip_map[c_name] = hd_c

    emitter.step_finished("hd_media_upgrade", photos_hd=len(hd_photo_map), clips_hd=len(hd_clip_map), elapsed_s=round(time.time() - t_hd, 1))
    print(f"  ✓ Non-Negotiable HD Gate: {len(hd_photo_map)} photos (>=2040p) + {len(hd_clip_map)} clips (1080x1920 Vulkan+CAS) ready in {time.time() - t_hd:.1f}s")

    hero = Path(by_name["press_04.jpg"]["src"])
    _build_cover(hero)
    print(f"  ✓ Created Viral Cover: {FRONT_JPG.name}")
    emitter.step_finished("prepare_assets", cover=FRONT_JPG.name, audio_beats=len(beat_files))

    plan: List[Dict] = []
    used_attributions: List[str] = []
    for b_idx, (beat_tag, subcuts) in enumerate(BEAT_VISUAL_MAP):
        b_dur = beat_durations[b_idx] + (loop_tail if b_idx == len(BEAT_VISUAL_MAP) - 1 else 0.0)
        n_sub = len(subcuts)
        if b_idx == 0:
            cut_durs = allocate_hook_cut_durations(b_dur, n_sub, front_target_s=1.65)
        else:
            sub_dur = round(b_dur / n_sub, 2)
            rem = round(b_dur - sub_dur * n_sub, 2)
            cut_durs = [round(sub_dur + (rem if s_i == n_sub - 1 else 0.0), 2) for s_i in range(n_sub)]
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
                    "credit_override": "Times of India / India Today / ABP Live" if s_num == 0 else "",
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
                    "attribution": f"Mixkit Free License + {m_ph.get('attribution', 'News18 Marathi')}",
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
                attr = m.get("attribution") or f"{m.get('artist', '')} ({m.get('license_raw', '')})".strip()
                entry = {
                    "type": "photo",
                    "src": m["src"],
                    "dur": dur,
                    "license": lic,
                    "beat": beat_tag,
                    "beat_idx": b_idx,
                    "is_police": fname in ("press_06.jpg", "press_10.jpg", "press_12.jpg", "press_04.jpg"),
                }
                if lic in ("cc_by", "press_editorial"):
                    entry["attribution"] = attr
                    if attr and f"{attr} [{m.get('license_raw', lic)}]" not in used_attributions:
                        used_attributions.append(f"{attr} [{m.get('license_raw', lic)}]")
                plan.append(entry)

    shot_json = CASE_DIR / "shot_plan.json"
    shot_json.write_text(json.dumps(plan, indent=2), encoding="utf-8")
    errs = validate_mix(plan, allow_procedural_floor=False, min_duration=74.0, max_duration=105.0)
    if errs:
        emitter.run_error(f"validate_mix failed: {errs}")
        raise RuntimeError(f"REFUSING TO RENDER: validate_mix failed: {errs}")
    n_photos = len({s["src"] for s in plan if s["type"] == "photo"})
    n_clips = sum(1 for s in plan if s["type"] == "video_clip")
    print(
        f"  ✓ shot_plan.json VALIDATED: {len(plan)} units | {sum(s['dur'] for s in plan):.2f}s | "
        f"{n_photos} unique press photos + {n_clips} emotion B-roll clips + 9 dossiers"
    )

    beats_meta = [
        {
            "beat_id": f"beat_{i+1:02d}",
            "act": BEAT_NARRATIONS_11[i][0],
            "narration": BEAT_NARRATIONS_11[i][1],
            "caption": CAPTIONS_11[i][0],
            "duration_s": beat_durations[i] + (loop_tail if i == len(BEAT_NARRATIONS_11) - 1 else 0.0),
        }
        for i in range(len(BEAT_NARRATIONS_11))
    ]
    cuts_meta = [
        {
            "cut_index": c_i,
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
        emitter.run_error(f"Pre-render Hybrid QA failed: {pre_qa.findings}")
        raise RuntimeError(f"Hybrid Pre-Render QA blocked build: {pre_qa.findings}")

    emitter.step_started("render_rust_qsv")
    ffmpeg_contract.get_fast_h264_encoder()

    def _render_unit(item: Tuple[int, Dict]) -> Path:
        u_idx, unit = item
        out_u = build_dir / f"unit_{u_idx+1:02d}.mp4"
        frames = max(24, int(round(unit["dur"] * 30)))
        b_idx = unit["beat_idx"]
        cap_hi, big_num = CAPTIONS_11[b_idx]
        is_first_in_beat = (u_idx == 0) or (plan[u_idx - 1]["beat_idx"] != b_idx)
        show_num = big_num if is_first_in_beat else None

        if unit["type"] == "video_clip":
            badge = unit["badge"]
            b_col = DANGER_RED if ("danger" in unit["emotion"] or "raid" in badge.lower() or "fire" in badge.lower()) else ACCENT
            credit = unit.get("attribution", "")
        elif unit.get("is_police"):
            badge = "LATUR POLICE • PRESS FILE"
            b_col = WARN_AMBER
            credit = unit.get("attribution", "")
        elif unit.get("license") == "press_editorial":
            badge = "PRESS ARCHIVE • CASE FILE"
            b_col = WARN_AMBER
            credit = unit.get("attribution", "")
        else:
            badge = "VIRAL COLD OPEN • LATUR" if unit.get("scene_idx") == 0 else "FORENSIC DOSSIER • INDIA"
            b_col = DANGER_RED if unit.get("scene_idx") in (0, 8) else ACCENT
            credit = unit.get("credit_override", "")

        ov_im = _build_hud_overlay_rgba(badge, cap_hi, show_num, credit=credit, badge_color=b_col)
        ov_raw = build_dir / f"u_{u_idx+1:02d}.ov.rgba"
        ov_raw.write_bytes(ov_im.tobytes())

        if unit.get("is_split_hook"):
            ov_png = build_dir / f"u_{u_idx+1:02d}.ov.png"
            ov_im.save(ov_png, format="PNG")
            render_split_screen_hook_unit(
                clip_path=Path(unit["src"]),
                photo_path=Path(unit["photo_src"]),
                overlay_png=ov_png,
                out_mp4=out_u,
                duration_s=unit["dur"],
                seek_s=unit["seek_s"],
            )
            ov_png.unlink(missing_ok=True)
        elif unit["type"] == "video_clip":
            _pipe_clip_through_rust_to_qsv(
                Path(unit["src"]), unit["emotion"], ov_raw, frames, unit["seek_s"], out_u
            )
        elif unit["type"] == "photo":
            bg_im = _fit_photo_slate(Path(unit["src"]), BG_W, BG_H)
            bg_raw = build_dir / f"u_{u_idx+1:02d}.bg.rgb"
            bg_raw.write_bytes(bg_im.tobytes())
            z0, z1 = ("1.00", "1.12") if u_idx % 2 == 0 else ("1.12", "1.01")
            pan_x = "0.35" if u_idx % 3 == 0 else ("-0.35" if u_idx % 3 == 1 else "0.0")
            pan_y = "0.20" if u_idx % 2 == 0 else "-0.20"
            _pipe_rust_to_qsv(
                ["photo", str(bg_raw), str(BG_W), str(BG_H), str(ov_raw), str(frames), z0, z1, pan_x, pan_y],
                out_u,
            )
            bg_raw.unlink(missing_ok=True)
        else:
            base_im, anim_mode = _build_static_graphic_base(unit["scene_idx"])
            if unit["scene_idx"] == 0:
                zoomed_collage = base_im.resize((BG_W, BG_H), Image.Resampling.LANCZOS)
                base_raw = build_dir / f"u_{u_idx+1:02d}.base.rgb"
                base_raw.write_bytes(zoomed_collage.tobytes())
                _pipe_rust_to_qsv(
                    ["photo", str(base_raw), str(BG_W), str(BG_H), str(ov_raw), str(frames), "1.00", "1.08", "0.0", "0.0"],
                    out_u,
                )
            else:
                base_raw = build_dir / f"u_{u_idx+1:02d}.base.rgb"
                base_raw.write_bytes(base_im.tobytes())
                _pipe_rust_to_qsv(
                    ["graphic", str(base_raw), str(ov_raw), str(anim_mode), str(frames)],
                    out_u,
                )
            base_raw.unlink(missing_ok=True)

        ov_raw.unlink(missing_ok=True)
        return out_u

    t_ren = time.time()
    with ThreadPoolExecutor(max_workers=6) as upool:
        unit_mp4s = list(upool.map(_render_unit, enumerate(plan)))
    ren_sec = time.time() - t_ren
    emitter.step_finished("render_rust_qsv", units=len(unit_mp4s), elapsed_s=round(ren_sec, 2))
    print(f"  ✓ Rendered {len(unit_mp4s)} single-pass units via Rust+QSV in {ren_sec:.1f}s")

    emitter.step_started("audio_master_and_mux")

    cols, rows, pw, ph = 6, 5, 216, 384
    sheet = Image.new("RGB", (cols * pw, rows * ph), BG)
    for idx in range(min(cols * rows, len(unit_mp4s))):
        ftmp = build_dir / f"pf_{idx}.jpg"
        ss_sec = min(1.5, max(0.2, plan[idx]["dur"] * 0.45))
        ss_arg = ["-ss", f"{ss_sec:.2f}"] if plan[idx]["type"] == "video_clip" else []
        subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *ss_arg, "-i", str(unit_mp4s[idx]), "-vframes", "1", "-q:v", "3", str(ftmp)], check=True)
        with Image.open(ftmp) as pim:
            sheet.paste(pim.resize((pw, ph), Image.Resampling.LANCZOS), ((idx % cols) * pw, (idx // cols) * ph))
    sheet.save(PROOF_JPG, format="JPEG", quality=90)
    print(f"  ✓ Saved 6x5 proof sheet ({len(unit_mp4s)} cuts): {PROOF_JPG.name}")

    v_list = build_dir / "v_concat.txt"
    v_list.write_text("".join(f"file '{u.resolve().as_posix()}'\n" for u in unit_mp4s), encoding="utf-8")
    raw_mp4 = build_dir / "raw_video.mp4"
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(v_list), "-c", "copy", str(raw_mp4)], check=True)

    nar_wav = build_dir / "narration.wav"
    concat_in = []
    for bf in beat_files:
        concat_in.extend(["-i", str(bf)])
    fc_concat = "".join(f"[{i}:a]" for i in range(len(beat_files))) + f"concat=n={len(beat_files)}:v=0:a=1[aout]"
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        *concat_in, "-filter_complex", fc_concat, "-map", "[aout]",
        "-ar", "48000", "-ac", "2", str(nar_wav),
    ], check=True)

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
    print(
        f"  ✓ Hybrid Post-Render QA: passed={post_qa.passed} | score={post_qa.score}/100 | "
        f"res={ff_ver.get('resolution')} | lufs={ff_ver.get('lufs')} | drift={ff_ver.get('av_drift_s')}s"
    )
    if not post_qa.passed:
        emitter.run_error(f"Post-render Hybrid QA failed: {post_qa.findings}")
        raise RuntimeError(f"Hybrid Post-Render QA failed: {post_qa.findings}")

    plannotator.write_plannotator_html(
        PLANNOTATOR_HTML,
        job_id="latur_1cr_v2",
        topic="Latur Rs 1 Crore Fake-Death Insurance Murder Plot (Dec 2025)",
        beats=beats_meta,
        cuts=cuts_meta,
        qa_report=post_qa,
        contact_sheet_url=PROOF_JPG.name,
        cover_url=FRONT_JPG.name,
    )
    vault_paths = vault_and_ledger.export_obsidian_case(
        case_id="latur_1cr_fake_death_2025",
        title="Latur Rs 1 Crore Fake-Death Insurance Murder Plot",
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
            case_id="latur_1cr_fake_death_2025",
            title="Latur Rs 1 Crore Fake-Death Insurance Murder Plot",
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
    print(f"\n🎉 COMPLETED {OUT_MP4.name} ({video_dur:.2f}s) in {time.time() - t0:.1f}s ({OUT_MP4.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
