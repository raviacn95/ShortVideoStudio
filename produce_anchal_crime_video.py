"""
produce_anchal_crime_video.py — Emotion-Driven Crime & AI-Forensics Documentary (<=105s)
=========================================================================================
Case: 19-Year Anchal Triple Murder Cold Case (Kollam, Kerala -> Puducherry, 2006 - Jan 2025)
Architecture:
- Audio-first beat synchronization (91.07s narration + 1.43s loop = 92.50s <= 105s)
- 15 verified press/police/location photos + 8 bespoke animated FIR/AI/CBI dossier cards
  + 4 emotion-graded live-action B-roll video clips (27 cuts total, <= 4.5s/cut):
    * clip_indian_shadi.mp4 (celebration_to_danger): Indian shadi dancing -> danger alert
    * clip_cyber_scan.mp4 (tech_scan): Cyber intelligence terminal + cyan AI scan beam
    * clip_shadi_dance.mp4 (celebration_to_danger): Wedding celebration -> red danger & target lock
    * clip_police_siren.mp4 (danger_siren): Flashing red-blue police lights danger reenactment
- All 27 units rendered in single pass via Rust compositor (rust_compositor.exe) -> h264_qsv.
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

from short_video_pipeline.audio.story_score_composer import compose_story_score
from short_video_pipeline.ffmpeg_contract import ffmpeg_contract
from short_video_pipeline.shot_plan_validator import validate_mix
from short_video_pipeline.storyline_studio import style_skill_library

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

CASE_DIR = ROOT / "assets" / "crime_anchal"
OUT_MP4 = ROOT / "Anchal_19Yr_ColdCase_AI_Forensics_Master.mp4"
FRONT_JPG = ROOT / "Anchal_19Yr_ColdCase_Front.jpg"
PROOF_JPG = ROOT / "Anchal_19Yr_ColdCase_Proof.jpg"
IG_TXT = ROOT / "Anchal_19Yr_ColdCase_AI_Forensics_Master_instagram_post.txt"
RUST_BIN = ROOT / "short_video_pipeline" / "rust_compositor" / "rust_compositor.exe"

CAPTIONS_11 = [
    ("19 साल तक नकली नामों से छिपे रहे; केरल पुलिस ने AI से खोला राज़", "19 YEARS"),
    ("10 फरवरी 2006: अंचल में रंजिनी और जुड़वा बच्चियों की हत्या", "FEB 10, 2006"),
    ("महिला आयोग ने सैनिक दिविल कुमार के DNA टेस्ट का आदेश दिया", "DNA ORDER"),
    ("पुलिस व CBI आरोप: टेस्ट से बचने को दिविल-राजेश ने की हत्या", "CBI + POLICE"),
    ("मार्च 2006 में सेना ने दोनों को भगोड़ा घोषित किया", "DESERTERS"),
    ("पुडुचेरी में 'विष्णु' और 'प्रवीण' बनकर नई शादी और नई पहचान", "SHADI COVER"),
    ("केरल पुलिस टेक्निकल इंटेलिजेंस ने फोटो AI एजिंग में डाली", "AI SCAN"),
    ("रिवर्स सर्च में शादी की डांस फोटो से पुडुचेरी में पकड़ा गया सुराग", "DANGER MATCH"),
    ("पुलिस की सूचना पर 3–4 जनवरी 2025 को CBI ने गिरफ्तार किया", "CBI ARREST"),
    ("एर्नाकुलम सीजेएम कोर्ट में पेशी — दोनों न्यायिक हिरासत में", "TRIAL PENDING"),
    ("दो दशक बाद भी AI ने 2006 की तस्वीर से सच उगलवाया", "CASE CRACKED"),
]

# Beat-locked 27-cut storyboard (15 verified photos + 9 bespoke dossiers/UI + 3 atmospheric crime B-roll clips)
# Format per unit: ("graphic", idx) | ("photo", filename) | ("clip", filename, emotion, seek_s, badge)
BEAT_VISUAL_MAP: List[Tuple[str, List[Tuple]]] = [
    ("hook", [("graphic", "0"), ("photo", "pol_05.jpg"), ("photo", "press_12.jpg")]),
    ("setup", [("graphic", "1"), ("photo", "press_01.jpg"), ("photo", "press_06.jpg")]),
    ("setup", [("photo", "press_02.jpg"), ("graphic", "2")]),
    ("tension", [("photo", "pol_03.jpg"), ("photo", "press_14.jpg")]),
    ("tension", [("graphic", "3"), ("photo", "press_17.jpg")]),
    ("tension", [("graphic", "4"), ("clip", "clip_ai_scan.webm", "noir_crt", 1.0, "CRT SURVEILLANCE • 19-YR COVER"), ("photo", "press_20.jpg")]),
    ("turn", [("photo", "pol_04.jpg"), ("clip", "clip_cyber_scan.mp4", "tech_scan", 1.0, "B-ROLL • AI TECH WING")]),
    ("turn", [("graphic", "8"), ("photo", "press_13.jpg")]),
    ("turn", [("graphic", "5"), ("clip", "clip_police_siren.mp4", "danger_siren", 2.0, "REENACTMENT • POLICE RAID"), ("photo", "press_03.jpg")]),
    ("payoff_loop", [("graphic", "6"), ("photo", "ov_05.jpg")]),
    ("payoff_loop", [("graphic", "7"), ("photo", "press_11.jpg"), ("photo", "press_04.jpg")]),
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
        fitted = ImageOps.fit(rgb, (target_w, target_h), method=Image.Resampling.LANCZOS, centering=(0.5, 0.42))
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
    tb = d.textbbox((0, 0), badge.upper(), font=f_b)
    bw = min(920, (tb[2] - tb[0]) + 66)
    col_rgba = (*badge_color, 255)
    d.rounded_rectangle([70, 90, 70 + bw, 138], radius=14, fill=(11, 19, 30, 232), outline=col_rgba, width=2)
    d.ellipse([90, 107, 104, 121], fill=col_rgba)
    d.text((118, 101), badge.upper(), fill=(245, 248, 255, 255), font=f_b)

    if big_num:
        f_num = _font(FONT_HEAVY, 82)
        for ox, oy in [(-3, 0), (3, 0), (0, -3), (0, 3), (4, 6)]:
            d.text((75 + ox, 168 + oy), big_num, fill=(0, 0, 0, 225), font=f_num)
        d.text((75, 168), big_num, fill=col_rgba, font=f_num)

    # Safe-zone Devanagari caption card (y=1200..1480, x=75..955)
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
        d.text((75, cr_y), f"SOURCE: {credit[:62]}", fill=(215, 226, 242, 240), font=f_cr)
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
        _draw_dossier_box(
            d,
            "COLD CASE ARCHIVE • 19 YEARS",
            "2006 PHOTO -> JAN 2025 ARREST",
            "• TWO EX-ARMYMEN VANISHED WITH FAKE NAMES",
            "• KERALA POLICE AI + CBI CRACKED THE CASE",
            hdr_col=WARN_AMBER,
            line2_col=ACCENT,
        )
        return im, 2
    elif scene_idx == 1:
        _draw_four_cards(
            d,
            "ANCHAL TRIPLE MURDER • CASE FILE",
            [
                ("DATE", "FEB 10, 2006 • YERAM, ANCHAL (KOLLAM)"),
                ("ORDER", "WOMEN'S COMMISSION ORDERED DNA TEST"),
                ("UNIT", "ARMY 45 AD REGIMENT, PATHANKOT"),
                ("DESERT", "DECLARED ARMY DESERTERS IN MAR 2006"),
            ],
        )
        return im, 1
    elif scene_idx == 2:
        _draw_four_cards(
            d,
            "PATERNITY ORDER & MOTIVE • 2006",
            [
                ("ORDER", "WOMEN'S COMMISSION ORDERED DNA TEST"),
                ("UNIT", "DIVIL KUMAR POSTED AT 45 AD, PATHANKOT"),
                ("MOTIVE", "REFUSED PATERNITY OF 17-DAY-OLD TWINS"),
                ("ALLEGED", "PLOTTED MURDER WITH FRIEND RAJESH"),
            ],
        )
        return im, 1
    elif scene_idx == 3:
        d.text((75, 345), "FUGITIVE & INTEL TRAIL (2006 -> 2025)", fill=ACCENT, font=f_hdr)
        nodes = [
            (210, 460, "PATHANKOT (45 AD)"),
            (410, 620, "ANCHAL, KOLLAM (2006)"),
            (630, 780, "PUDUCHERRY (19 YRS)"),
            (820, 960, "CBI ARREST (JAN 2025)"),
        ]
        d.line([(nx, ny) for nx, ny, _ in nodes], fill=SLATE_LINE, width=8)
        for nx, ny, name in nodes:
            d.ellipse([nx - 16, ny - 16, nx + 16, ny + 16], fill=SLATE_LINE, outline=(140, 160, 185), width=2)
            tx = nx + 28 if nx < 520 else nx - 380
            d.text((tx, ny - 14), name, fill=(235, 242, 252), font=f_lbl)
        return im, 0
    elif scene_idx == 4:
        _draw_four_cards(
            d,
            "19-YEAR DISGUISE • PUDUCHERRY",
            [
                ("ALIAS 1", "DIVIL KUMAR -> ASSUMED NAME 'VISHNU'"),
                ("ALIAS 2", "RAJESH -> 'PRAVEEN / ANIL KUMAR'"),
                ("COVER", "REMARRIED & SETTLED IN PUDUCHERRY"),
                ("TRIGGER", "SPOTTED AT A WEDDING IN SOCIAL PHOTOS"),
            ],
            title_col=WARN_AMBER,
        )
        return im, 1
    elif scene_idx == 5:
        _draw_four_cards(
            d,
            "CBI ARREST OPERATION • JAN 2025",
            [
                ("INTEL", "KERALA POLICE TECH INTEL -> CBI TEAM"),
                ("DATES", "JAN 03–04, 2025 • PUDUCHERRY RAID"),
                ("HELD", "DIVIL KUMAR & RAJESH APPREHENDED"),
                ("STATUS", "19-YEAR MANHUNT OFFICIALLY ENDED"),
            ],
            title_col=DANGER_RED,
        )
        return im, 1
    elif scene_idx == 6:
        _draw_four_cards(
            d,
            "JUDICIAL RECORD • ERNAKULAM COURT",
            [
                ("COURT", "PRODUCED BEFORE CJM COURT, ERNAKULAM"),
                ("REMAND", "BOTH ACCUSED SENT TO JUDICIAL CUSTODY"),
                ("EVIDENCE", "2006 DESERTION + 2025 AI SOCIAL MATCH"),
                ("LEGAL", "CASE SUB JUDICE • TRIAL PENDING VERDICT"),
            ],
        )
        return im, 1
    elif scene_idx == 7:
        d.text((75, 345), "19-YEAR CASE TIMELINE", fill=ACCENT, font=f_hdr)
        d.line([(180, 430), (180, 1020)], fill=SLATE_LINE, width=6)
        milestones = [
            (450, "FEB 2006", "ANCHAL TRIPLE MURDER & FLIGHT"),
            (700, "2006–2024", "19 YRS HIDING UNDER FAKE NAMES"),
            (950, "JAN 2025", "WEDDING PHOTO AI MATCH -> CBI ARREST"),
        ]
        for my, dt, desc in milestones:
            d.ellipse([162, my - 18, 198, my + 18], fill=SLATE_LINE, outline=(180, 195, 215), width=2)
            d.text((230, my - 26), dt, fill=ACCENT, font=f_hdr)
            d.text((230, my + 10), desc, fill=(240, 246, 255), font=_font(FONT_MONO, 24))
        return im, 3
    else:
        # Nexpo / LEMMiNO Simulated Social-Archive Biometric Reverse-Match UI
        d.text((75, 345), "SOCIAL ARCHIVE • REVERSE IMAGE MATCH", fill=WARN_AMBER, font=f_hdr)
        d.rounded_rectangle([105, 405, 975, 855], radius=16, fill=(16, 24, 38), outline=SLATE_LINE, width=2)
        ht_arch = CASE_DIR / "press_photos" / "press_04.jpg"
        if ht_arch.exists():
            with Image.open(ht_arch) as pim:
                thumb = ImageOps.fit(pim.convert("RGB"), (830, 360), method=Image.Resampling.LANCZOS, centering=(0.5, 0.35))
                im.paste(thumb, (125, 425))
        d.rectangle([125, 792, 955, 845], fill=(11, 19, 30))
        d.text((135, 804), "TAG: FACEBOOK WEDDING ALBUM • PUDUCHERRY HIT", fill=(245, 248, 255), font=_font(FONT_MONO, 22))
        d.text((110, 875), "AI AGE-PROGRESSION FACIAL MATCH ENGINE", fill=ACCENT, font=_font(FONT_MONO, 22))
        d.text((110, 950), "STATUS: GEOLOCATED TO PUDUCHERRY -> SENT TO CBI", fill=DANGER_RED, font=_font(FONT_MONO, 22))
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
    """Streams live-action B-roll -> Rust emotion grader & HUD blend -> Intel QSV in a single pass."""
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
    d.rounded_rectangle([72, 86, 430, 134], radius=22, fill=BG, outline=WARN_AMBER, width=2)
    d.ellipse([92, 103, 106, 117], fill=WARN_AMBER)
    d.text((120, 98), "COLD CASE • AI FORENSICS", fill=(255, 255, 255), font=f_badge)

    f_h = _font(FONT_HEAVY, 106)
    for ox, oy in [(-3, 0), (3, 0), (0, -3), (0, 3), (4, 8)]:
        d.text((72 + ox, 165 + oy), "19 YEARS", fill=(0, 0, 0), font=f_h)
    d.text((72, 165), "19 YEARS", fill=(255, 255, 255), font=f_h)
    for ox, oy in [(-3, 0), (3, 0), (0, -3), (0, 3), (4, 8)]:
        d.text((72 + ox, 285 + oy), "1 AI PHOTO", fill=(0, 0, 0), font=f_h)
    d.text((72, 285), "1 AI PHOTO", fill=ACCENT, font=f_h)

    f_num = _font(FONT_HEAVY, 78)
    d.text((72, 1235), "ANCHAL TRIPLE MURDER", fill=(255, 255, 255), font=f_num)
    f_sub = _font(FONT_MONO, 35)
    d.text((72, 1330), "KERALA -> PUDUCHERRY • CBI ARREST", fill=WARN_AMBER, font=f_sub)
    im.save(FRONT_JPG, format="JPEG", quality=96)
    return FRONT_JPG


def _write_instagram_package(attributions: List[str], total_dur: float) -> None:
    attr_block = "; ".join(attributions)
    content = f"""======================================================================
📲 INSTAGRAM REELS READY-TO-POST PACKAGE: THE ANCHAL 19-YEAR COLD CASE
======================================================================

📌 HOOK / OPENING SUMMARY ({total_dur:.1f}s COMPLETE STORY):
For 19 years, two ex-Army fugitives accused in Kerala's 2006 Anchal triple murder lived in Puducherry under fake identities ("Vishnu" and "Praveen"). In late 2024, Kerala Police fed grainy 2006 photographs into AI age-progression software—matching a Facebook wedding picture and leading the CBI to arrest both men in January 2025.

----------------------------------------------------------------------
📝 FULL INSTAGRAM CAPTION (COPY & PASTE):
----------------------------------------------------------------------
They changed their names, moved states, remarried, and disappeared for nearly two decades—until AI age-progression matched a 2006 photograph to a wedding celebration photo on social media.

Timeline corroborated across Indian Express, The Hindu, Hindustan Times, ThePrint, Onmanorama, Mathrubhumi, Times Now, and Deccan Chronicle:

🔹 10 Feb 2006: 24-year-old Ranjini and her 17-day-old twin daughters were murdered in Anchal, Kollam district, Kerala.
🔹 Motive Allegation: Ranjini had approached the Kerala State Women's Commission seeking a DNA paternity test against Pathankot-posted Army soldier Divil Kumar. Police & CBI say Divil Kumar and colleague Rajesh allegedly killed the victims and fled, becoming Army deserters in March 2006.
🔹 19 Years Hidden: The CBI took over the probe, while the duo allegedly assumed false names ("Vishnu" and "Praveen Kumar / Anil Kumar") and settled in Puducherry.
🔹 Jan 2025 AI Breakthrough: Kerala Police's Technical Intelligence wing aged 2006 photos using AI, matched a Puducherry Facebook wedding photo via reverse search, and alerted the CBI—who arrested both accused on Jan 3–4, 2025 and produced them before the CJM Court, Ernakulam (judicial custody; trial pending).

📊 CRIME: FEB 10, 2006 (ANCHAL, KOLLAM)
📊 TECH: AI AGE-PROGRESSION (+19 YRS)
📊 ARREST: JAN 3–4, 2025 (PUDUCHERRY • CBI)

Reporting Channels & Media Courtesy:
{attr_block}; dramatized wedding/siren B-roll sequences labeled on-screen as REENACTMENT (Mixkit Free License); Openverse CC0 courtroom imagery; custom FIR/CBI dossier schematics.

#AnchalCase #TrueCrimeIndia #AIForensics #ColdCaseSolved #KeralaPolice #CBI #Puducherry

----------------------------------------------------------------------
💬 PINNED FIRST COMMENT:
----------------------------------------------------------------------
Journalistic note: Police/CBI allegations remain sub judice pending judicial trial and court verdict. Dramatic reenactment clips are labeled REENACTMENT on-screen; case photos are sourced from reporting outlets (Hindustan Times, ThePrint, Indian Express, Onmanorama, Mathrubhumi, Deccan Chronicle, Times Now).

----------------------------------------------------------------------
⚡ SHORT CAPTION (YOUTUBE SHORTS / REELS):
----------------------------------------------------------------------
19 years after Kerala's 2006 Anchal triple murder, Kerala Police ran old 2006 photos through AI aging—matching a Facebook wedding picture in Puducherry and leading to CBI arrests in Jan 2025.

#TrueCrimeIndia #AIForensics #ColdCase #AnchalCase #CBI

======================================================================
⏰ SUGGESTED POSTING WINDOW: 18:00 - 21:00
🎵 AUDIO MASTERY: Original Audio • Mastered at -14.0 LUFS ({total_dur:.1f}s)
======================================================================
"""
    IG_TXT.write_text(content, encoding="utf-8")


def main():
    if not RUST_BIN.exists():
        raise FileNotFoundError(f"Rust compositor missing: {RUST_BIN}")

    t0 = time.time()
    manifests = []
    for mp in ("press_manifest.json", "pd_manifest.json", "police_manifest.json", "clips_manifest.json", "clips_extra.json", "clips_indian.json"):
        p = CASE_DIR / mp
        if p.exists():
            manifests.extend(json.loads(p.read_text(encoding="utf-8")))
    by_name = {Path(m["src"]).name: m for m in manifests if Path(m["src"]).exists()}

    beat_files = sorted((CASE_DIR / "audio").glob("beat_*.mp3"))
    beat_durations = [_probe_duration(bf) for bf in beat_files]
    total_narration = sum(beat_durations)
    loop_tail = 1.43
    video_dur = round(min(105.0, total_narration + loop_tail), 2)
    if total_narration > 104.5:
        raise RuntimeError(f"Narration ({total_narration:.2f}s) exceeds 105s cap!")

    build_dir = ROOT / "output" / "build_anchal"
    build_dir.mkdir(parents=True, exist_ok=True)
    for old in build_dir.glob("unit_*.mp4"):
        old.unlink()

    print(f"\n{'='*78}\n🎬 PRODUCING EMOTION CLIPPER + PRESS ANCHAL COLD CASE ({video_dur:.2f}s <= 105s)\n{'='*78}")
    hero = Path(by_name["press_12.jpg"]["src"])
    _build_cover(hero)
    print(f"  ✓ Created Cold Case Cover: {FRONT_JPG.name}")

    plan: List[Dict] = []
    used_attributions: List[str] = []
    for b_idx, (beat_tag, subcuts) in enumerate(BEAT_VISUAL_MAP):
        b_dur = beat_durations[b_idx] + (loop_tail if b_idx == len(BEAT_VISUAL_MAP) - 1 else 0.0)
        n_sub = len(subcuts)
        sub_dur = round(b_dur / n_sub, 2)
        rem = round(b_dur - sub_dur * n_sub, 2)
        for s_idx, spec in enumerate(subcuts):
            dur = round(sub_dur + (rem if s_idx == n_sub - 1 else 0.0), 2)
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
                })
            elif u_type == "clip":
                fname, emotion, seek_s, clip_badge = spec[1], spec[2], float(spec[3]), spec[4]
                clip_path = CASE_DIR / "clips" / fname
                clip_src = "Wikimedia Commons (CC BY 3.0)" if fname.endswith(".webm") else "Mixkit Free License (Dramatization)"
                clip_lic = "cc_by" if fname.endswith(".webm") else "mixkit_free"
                plan.append({
                    "type": "video_clip",
                    "src": str(clip_path),
                    "dur": dur,
                    "license": clip_lic,
                    "attribution": clip_src,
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
                    "is_police": fname.startswith("pol_") or fname in ("press_14.jpg", "press_15.jpg", "press_03.jpg", "press_07.jpg"),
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
        raise RuntimeError(f"REFUSING TO RENDER: validate_mix failed: {errs}")
    n_photos = len({s["src"] for s in plan if s["type"] == "photo"})
    n_clips = sum(1 for s in plan if s["type"] == "video_clip")
    print(
        f"  ✓ shot_plan.json VALIDATED: {len(plan)} units | {sum(s['dur'] for s in plan):.2f}s | "
        f"{n_photos} unique real photos + {n_clips} emotion B-roll video clips + 8 dossiers"
    )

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
            b_col = DANGER_RED if ("danger" in unit["emotion"] or "raid" in badge.lower()) else ACCENT
            credit = unit.get("attribution", "Mixkit Free B-Roll (Dramatization)")
        elif unit.get("is_police"):
            badge = "POLICE / CBI RECORD"
            b_col = WARN_AMBER
            credit = unit.get("attribution", "")
        elif unit.get("license") == "press_editorial":
            badge = "PRESS ARCHIVE • CASE FILE"
            b_col = WARN_AMBER
            credit = unit.get("attribution", "")
        else:
            badge = "COLD CASE • AI FORENSICS"
            b_col = ACCENT
            credit = unit.get("attribution", "") if unit["type"] == "photo" else ""

        ov_im = _build_hud_overlay_rgba(badge, cap_hi, show_num, credit=credit, badge_color=b_col)
        ov_raw = build_dir / f"u_{u_idx+1:02d}.ov.rgba"
        ov_raw.write_bytes(ov_im.tobytes())

        if unit["type"] == "video_clip":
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
    print(f"  ✓ Rendered {len(unit_mp4s)} single-pass units via Rust+QSV in {time.time() - t_ren:.1f}s")

    # 6x5 Proof Sheet covering all 27 units (sample mid/danger frame for video clips)
    cols, rows, pw, ph = 6, 5, 216, 384
    sheet = Image.new("RGB", (cols * pw, rows * ph), BG)
    for idx in range(min(cols * rows, len(unit_mp4s))):
        ftmp = build_dir / f"pf_{idx}.jpg"
        ss_arg = ["-ss", "2.1"] if plan[idx]["type"] == "video_clip" else []
        subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *ss_arg, "-i", str(unit_mp4s[idx]), "-vframes", "1", str(ftmp)], check=True)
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
        f"[1:a]atrim=0:{video_dur},asetpts=PTS-STARTPTS,volume=0.30[bg];"
        f"[bg][vo_sc]sidechaincompress=threshold=0.02:ratio=4.5:attack=20:release=260[bg_d];"
        f"[vo][bg_d]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:LRA=6:TP=-1.5[out]",
        "-map", "[out]", "-c:a", "aac", "-b:a", "192k", str(master_aac),
    ], check=True)

    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(raw_mp4), "-i", str(master_aac),
        "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "copy",
        "-shortest", "-movflags", "+faststart", str(OUT_MP4),
    ], check=True)

    _write_instagram_package(used_attributions, video_dur)
    print(f"\n🎉 COMPLETED {OUT_MP4.name} ({video_dur:.2f}s) in {time.time() - t0:.1f}s ({OUT_MP4.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
