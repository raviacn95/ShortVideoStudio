"""
produce_hathnikund_crime_video.py — True Crime & Forensics Documentary Pipeline
==============================================================================
Case: Hathnikund Barrage Case (Uttarakhand & Uttar Pradesh, Sep 2025 - May 2026)
Standards Enforced:
- Crime-reporting cold-open anomaly hook + 11-beat investigative narration + loop
- Strict legal hedging ('Police say' / 'Allegedly', sub-judice trial pending)
- Multi-channel editorial & blog reporting photos (via news_media_harvester.py)
  combined with verified PD/CC0/Wikimedia photos (17 real photos = 68.0%)
- Rust single-pass compositor (rust_compositor.exe) piped directly to Intel QSV h264_qsv
- Validated 78s shot_plan.json (allow_procedural_floor=False) + -14.0 LUFS mix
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
from short_video_pipeline.shot_plan_validator import build_78s_shot_plan, validate_mix

W, H = 1080, 1920
BG_W, BG_H = 1280, 2276
BG = (11, 19, 30)
ACCENT = (56, 189, 248)
WARN_AMBER = (245, 158, 11)
SLATE_LINE = (42, 60, 82)

FONT_DEV_BOLD = "C:/Windows/Fonts/Nirmala.ttc"
FONT_SANS_BOLD = "C:/Windows/Fonts/segoeuib.ttf"
FONT_HEAVY = "C:/Windows/Fonts/impact.ttf"
FONT_MONO = "C:/Windows/Fonts/consolab.ttf"

CASE_DIR = ROOT / "assets" / "crime_hathnikund"
OUT_MP4 = ROOT / "Hathnikund_Barrage_Forensic_Case_Master.mp4"
FRONT_JPG = ROOT / "Hathnikund_Barrage_Case_Front.jpg"
PROOF_JPG = ROOT / "Hathnikund_Barrage_Case_Proof.jpg"
IG_TXT = ROOT / "Hathnikund_Barrage_Forensic_Case_Master_instagram_post.txt"
RUST_BIN = ROOT / "short_video_pipeline" / "rust_compositor" / "rust_compositor.exe"

# 17 visually-vetted real photos with ZERO identifiable people (locations, scenes, forensic equipment & court)
NARRATIVE_PHOTO_ORDER = [
    "press_08.jpg",   # thehindu.com: Hathnikund Barrage floodwaters (Cold Open Hook)
    "press_03.jpg",   # rediff.com: Uttarakhand river gorge (Cold Open)
    "neutral_71.jpg", # Wikimedia CC BY-SA: Doon Valley / Dehradun hills
    "press_04.jpg",   # dailypioneer.com: Crime scene tape (Complaint)
    "real_60.jpg",    # Openverse PD: Telecom cell tower (CDR trace)
    "cc0_31.jpg",     # Openverse CC0: Wall CCTV camera
    "press_05.jpg",   # tribuneindia.com: Crime scene tape (Investigation)
    "neutral_70.jpg", # Openverse CC0: Empty dark road near water (Night corridor)
    "wiki_54.jpg",    # Wikimedia CC BY-SA: Dakpathar Barrage / Shakti Canal headworks
    "cc0_33.jpg",     # Openverse CC0: Police patrol car
    "ov_17.jpg",      # Openverse CC BY-SA: Forensic magnifying glass
    "real_02.jpg",    # Wikimedia CC BY-SA: Yamuna bridge Uttarakhand
    "press_14.jpg",   # airial.travel: Dakpathar Barrage waterway
    "press_12.jpg",   # amarujala.com: Saharanpur Yamuna floodwater at Hathnikund
    "real_01.jpg",    # Wikimedia CC BY-SA: Hathnikund Barrage gates
    "press_16.jpg",   # timesofindia.indiatimes.com: Indian Police FSL DNA pipetting
    "ov_15.jpg",      # Openverse CC BY-SA: Law book & gavel (Trial pending)
]

CAPTIONS_11 = [
    ("16 अक्टूबर: हथिनीकुंड बैराज पर मिला अज्ञात शव", "7 MONTHS"),
    ("7 सितंबर: देहरादून के विकासनगर से लापता हुई रिया", "SEP 07, 2025"),
    ("पिता गोपाल कश्यप की शिकायत — शाहबाज़ पर आरोप", "VIKASNAGAR"),
    ("पुलिस के हाथ लगे दो डिजिटल सुराग: CDR और CCTV", "CDR + CCTV"),
    ("गिरफ्तारी के बाद पुलिस का बयान — कुल्हाल में वारदात", "ARRESTED"),
    ("आरोप: फैज़ान व नाबालिग संग शक्ति नहर में शव फेंका", "TRIAL PENDING"),
    ("गोताखोरों को नहर खाली मिली; दुपट्टा और बाइक ज़ब्त", "SHAKTI CANAL"),
    ("यमुना की धारा से सहारनपुर के हथिनीकुंड तक सफर", "SAHARANPUR"),
    ("पहचान असंभव थी — जांच का एकमात्र सहारा: DNA टेस्ट", "FORENSICS"),
    ("मई 2026: माता-पिता के DNA से मैच, जमानत का विरोध", "DNA MATCH"),
    ("7 महीने बाद विज्ञान ने खोला नहर का राज़ — सबसे बड़ा सबूत", "CASE SOLVED"),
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
    """Grades real press/documentary photos cleanly while keeping top & bottom safe zones dark."""
    with Image.open(photo_path) as im:
        rgb = ImageOps.exif_transpose(im).convert("RGB")
        fitted = ImageOps.fit(rgb, (target_w, target_h), method=Image.Resampling.LANCZOS, centering=(0.5, 0.45))
    arr = np.array(fitted, dtype=np.float32)
    y = np.linspace(0.0, 1.0, target_h, dtype=np.float32)[:, None]
    x = np.linspace(0.0, 1.0, target_w, dtype=np.float32)[None, :]
    dist = np.sqrt(((x - 0.5) * 1.05) ** 2 + ((y - 0.40) * 0.95) ** 2)
    vig = np.clip((dist - 0.34) / 0.55, 0.0, 1.0) ** 1.7
    scrim = np.maximum(vig * 0.52, np.clip((y - 0.56) / 0.38, 0.0, 1.0) * 0.86)
    scrim = np.maximum(scrim, np.clip((0.18 - y) / 0.18, 0.0, 1.0) * 0.62)
    bg_arr = np.array(BG, dtype=np.float32)[None, None, :]
    arr = arr * (1.0 - scrim[:, :, None]) + bg_arr * scrim[:, :, None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def _build_hud_overlay_rgba(badge: str, caption_hi: str, big_num: str | None, credit: str = "", badge_color=ACCENT) -> Image.Image:
    """Renders crisp RGBA HUD badge, big metric, Devanagari caption card, and press/source attribution."""
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    f_b = _font(FONT_SANS_BOLD, 22)
    tb = d.textbbox((0, 0), badge.upper(), font=f_b)
    bw = min(920, (tb[2] - tb[0]) + 66)
    col_rgba = (*badge_color, 255)
    d.rounded_rectangle([70, 90, 70 + bw, 138], radius=14, fill=(11, 19, 30, 228), outline=col_rgba, width=2)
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
    d.rounded_rectangle([75, cy, 955, cy + card_h], radius=20, fill=(11, 19, 30, 234), outline=(56, 189, 248, 255), width=3)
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
    f_lbl = _font(FONT_MONO, 25)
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
    """Draws 8 bespoke documentary FIR/CDR/FSL dossier cards; returns (base_im, rust_anim_mode)."""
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
            "INTERSTATE COLD CASE DOSSIER",
            "OCT 16, 2025 • HATHNIKUND",
            "• UNIDENTIFIED TORSO RECOVERED (SAHARANPUR, UP)",
            "• 7 MONTHS LATER -> SOLVED BY FORENSIC DNA",
            hdr_col=WARN_AMBER,
            line2_col=ACCENT,
        )
        return im, 2
    elif scene_idx == 1:
        _draw_four_cards(
            d,
            "MISSING PERSON COMPLAINT • FIR RECORD",
            [
                ("DATE", "SEP 07, 2025 • VIKASNAGAR, DEHRADUN"),
                ("VICTIM", "RIYA KASHYAP (22) • JEEVANGARH"),
                ("PARENT", "GOPAL KASHYAP (FATHER / COMPLAINANT)"),
                ("NAMED", "SHAHBAZ (DHAKRANI) — HARASSMENT CLAIM"),
            ],
        )
        return im, 1
    elif scene_idx == 2:
        _draw_four_cards(
            d,
            "DIGITAL SURVEILLANCE & CDR LOG",
            [
                ("01", "CALL DETAIL RECORDS (CDR) TRACED"),
                ("02", "VIKASNAGAR STREET CCTV CORRELATED"),
                ("03", "TECHNICAL TRAIL -> SHAHBAZ PINPOINTED"),
                ("04", "PRIME SUSPECT ARRESTED BY POLICE"),
            ],
        )
        return im, 1
    elif scene_idx == 3:
        _draw_dossier_box(
            d,
            "ACCUSED FILING • SUB JUDICE RECORD",
            "SHAHBAZ, FAIZAN & 1 MINOR",
            "• POLICE CLAIM: STRANGULATION AT KULHAL",
            "• ALLEGATION UNDER TRIAL • NO VERDICT YET",
            hdr_col=WARN_AMBER,
            line2_col=WARN_AMBER,
        )
        return im, 2
    elif scene_idx == 4:
        _draw_four_cards(
            d,
            "SHAKTI CANAL SEARCH & SEIZURE",
            [
                ("DIVE", "MULTI-DAY CANAL SWEEPS: NO BODY FOUND"),
                ("ITEM", "VICTIM'S STOLE RECOVERED NEAR SCENE"),
                ("SEIZ", "ALLEGEDLY USED MOTORCYCLE SEIZED"),
                ("FLOW", "INVESTIGATION SHIFTED DOWNSTREAM"),
            ],
            title_col=WARN_AMBER,
        )
        return im, 1
    elif scene_idx == 5:
        d.text((75, 345), "HYDROLOGICAL DRIFT ROUTE (UK -> UP)", fill=ACCENT, font=f_hdr)
        nodes = [
            (210, 460, "KULHAL / VIKASNAGAR"),
            (410, 620, "SHAKTI CANAL"),
            (630, 780, "YAMUNA CONFLUENCE"),
            (820, 960, "HATHNIKUND BARRAGE"),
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
            "FORENSIC IDENTIFICATION RECORD",
            [
                ("REMAINS", "DECOMPOSED TORSO • VISUAL ID IMPOSSIBLE"),
                ("PARENTS", "BIOLOGICAL SAMPLES TAKEN FROM PARENTS"),
                ("LAB", "SENT TO FORENSIC SCIENCE LAB (FSL)"),
                ("TEST", "DNA PROFILING & PARENTAL MATCHING"),
            ],
        )
        return im, 1
    else:
        d.text((75, 345), "FORENSIC LAB DNA CONFIRMATION", fill=ACCENT, font=f_hdr)
        d.line([(180, 430), (180, 1020)], fill=SLATE_LINE, width=6)
        milestones = [
            (450, "OCT 16, 2025", "REMAINS FOUND AT HATHNIKUND BARRAGE"),
            (700, "PARENTAL DNA", "PARENTS' SAMPLES MATCHED AT FSL"),
            (950, "MAY 2026", "MATCH CONFIRMED • BAIL OPPOSED IN COURT"),
        ]
        for my, dt, desc in milestones:
            d.ellipse([162, my - 18, 198, my + 18], fill=SLATE_LINE, outline=(180, 195, 215), width=2)
            d.text((230, my - 26), dt, fill=ACCENT, font=f_hdr)
            d.text((230, my + 10), desc, fill=(240, 246, 255), font=_font(FONT_MONO, 24))
        return im, 3


def _pipe_rust_to_qsv(rust_args: List[str], out_mp4: Path, fps: int = 30) -> None:
    """Streams raw 1080x1920 RGB24 directly from Rust compositor into a single FFmpeg QSV encode pass."""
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
        raise RuntimeError(f"Rust->FFmpeg single-pass pipeline failed: rust_rc={r_rc}, ff_rc={ff_rc}")


def _build_respectful_cover(hero_photo_path: Path) -> Path:
    im = _fit_photo_slate(hero_photo_path, W, H)
    d = ImageDraw.Draw(im)
    f_badge = _font(FONT_SANS_BOLD, 22)
    d.rounded_rectangle([72, 86, 415, 134], radius=22, fill=BG, outline=WARN_AMBER, width=2)
    d.ellipse([92, 103, 106, 117], fill=WARN_AMBER)
    d.text((120, 98), "CRIME & FORENSIC FILE", fill=(255, 255, 255), font=f_badge)

    f_h = _font(FONT_HEAVY, 108)
    for ox, oy in [(-3, 0), (3, 0), (0, -3), (0, 3), (4, 8)]:
        d.text((72 + ox, 165 + oy), "7 MONTHS", fill=(0, 0, 0), font=f_h)
    d.text((72, 165), "7 MONTHS", fill=(255, 255, 255), font=f_h)
    for ox, oy in [(-3, 0), (3, 0), (0, -3), (0, 3), (4, 8)]:
        d.text((72 + ox, 285 + oy), "DNA MATCH", fill=(0, 0, 0), font=f_h)
    d.text((72, 285), "DNA MATCH", fill=ACCENT, font=f_h)

    f_num = _font(FONT_HEAVY, 78)
    d.text((72, 1235), "HATHNIKUND BARRAGE", fill=(255, 255, 255), font=f_num)
    f_sub = _font(FONT_MONO, 36)
    d.text((72, 1330), "2-STATE CANAL MYSTERY • SOLVED", fill=WARN_AMBER, font=f_sub)
    im.save(FRONT_JPG, format="JPEG", quality=96)
    return FRONT_JPG


def _write_sober_instagram_package(attributions: List[str]) -> None:
    attr_block = "; ".join(attributions)
    content = f"""======================================================================
📲 INSTAGRAM REELS READY-TO-POST PACKAGE: THE HATHNIKUND BARRAGE CASE
======================================================================

📌 HOOK / OPENING SUMMARY:
On 16 October 2025, an unrecognizable torso surfaced downstream at the Hathnikund Barrage in Saharanpur, UP. Seven months later, forensic DNA matching in May 2026 solved the identity—linking it back to a missing-person case filed in Vikasnagar, Dehradun on 7 September 2025 (matter sub judice; trial pending).

----------------------------------------------------------------------
📝 FULL INSTAGRAM CAPTION (COPY & PASTE):
----------------------------------------------------------------------
On 16 October 2025, an unidentified torso was recovered downstream at the Hathnikund Barrage—visual identification was impossible. Seven months later, a Forensic Science Laboratory (FSL) DNA report connected two states and confirmed the victim's identity.

Timeline corroborated across police disclosures and May 2026 news reports (PTI, Hindustan Times, ThePrint, Tribune India, Daily Pioneer, Rediff):

🔹 7 Sep 2025: 22-year-old Riya Kashyap of Jeevangarh (Vikasnagar, Dehradun) went missing; her father Gopal Kashyap filed a missing complaint naming Shahbaz of Dhakrani village for prior harassment.
🔹 Digital Trail: Using Call Detail Records (CDR) and CCTV footage, Vikasnagar police arrested Shahbaz. Police say he alleged luring her to Kulhal and strangling her, and named two accomplices (Faizan and a minor) in dumping the body into the Shakti Canal.
🔹 Dead-End Search: Canal searches by divers found no body, though police recovered a stole and seized an allegedly used motorcycle.
🔹 May 2026 DNA Breakthrough: FSL DNA comparison against Riya Kashyap's parents matched the remains recovered at Hathnikund Barrage, allowing the prosecution to oppose bail applications (trial pending).

📊 RECOVERY: OCT 16, 2025 (HATHNIKUND)
📊 IDENTIFICATION: FSL DNA MATCH (MAY 2026)
📊 LEGAL STATUS: TRIAL PENDING

Reporting Channels, Blogs & Archival Media Courtesy:
{attr_block}; supplemented by Public Domain & CC0 photography and forensic route schematics.

#HathnikundBarrage #Dehradun #TrueCrimeIndia #ForensicDNA #Vikasnagar #ShaktiCanal #Yamuna

----------------------------------------------------------------------
💬 PINNED FIRST COMMENT:
----------------------------------------------------------------------
Journalistic note: Police-recorded disclosures remain allegations pending trial and judicial verdict. Cross-verified across PTI, Hindustan Times, ThePrint, Tribune India, Daily Pioneer, and Rediff reporting (May 2026).

----------------------------------------------------------------------
⚡ SHORT CAPTION (YOUTUBE SHORTS / REELS):
----------------------------------------------------------------------
7 months after an unidentified torso surfaced at Hathnikund Barrage (Oct 16, 2025), FSL DNA profiling in May 2026 matched it to a missing 22-year-old woman from Vikasnagar, Dehradun. Allegations remain sub judice pending trial.

#HathnikundBarrage #ForensicScience #Dehradun #TrueCrimeIndia #DNAMatch

======================================================================
⏰ SUGGESTED POSTING WINDOW: 18:00 - 21:00
🎵 AUDIO MASTERY: Original Audio • Mastered at -14.0 LUFS
======================================================================
"""
    IG_TXT.write_text(content, encoding="utf-8")


def main():
    if not RUST_BIN.exists():
        raise FileNotFoundError(f"Rust compositor missing: {RUST_BIN}")

    t0 = time.time()
    pd_manifest = json.loads((CASE_DIR / "pd_manifest.json").read_text(encoding="utf-8"))
    press_manifest_path = CASE_DIR / "press_manifest.json"
    press_manifest = json.loads(press_manifest_path.read_text(encoding="utf-8")) if press_manifest_path.exists() else []
    combined_manifest = press_manifest + pd_manifest
    by_name = {Path(m["src"]).name: m for m in combined_manifest if Path(m["src"]).exists()}

    # Order real images chronologically along the cold-open investigative arc
    ordered_photos: List[Dict] = []
    used_attributions: List[str] = []
    for fname in NARRATIVE_PHOTO_ORDER:
        if fname in by_name:
            m = by_name[fname]
            lic = m["license"]
            attr = m.get("attribution") or f"{m.get('artist', '')} ({m.get('license_raw', '')})".strip()
            ordered_photos.append({
                "src": m["src"],
                "license": lic,
                "meta_license": m.get("license_raw", "PD/CC0"),
                "attribution": attr if lic in ("cc_by", "press_editorial") else "",
            })
            if lic in ("cc_by", "press_editorial") and attr and attr not in used_attributions:
                used_attributions.append(f"{attr} [{m.get('license_raw', lic)}]")

    build_dir = ROOT / "output" / "build_hathnikund"
    build_dir.mkdir(parents=True, exist_ok=True)
    for old in build_dir.glob("unit_*.mp4"):
        old.unlink()

    print(f"\n{'='*76}\n🎬 RE-CREATING CRIME DOCUMENTARY (PRESS/BLOG PHOTOS + CRIME HOOK + RUST)\n{'='*76}")
    hero = Path(by_name.get("real_01.jpg", combined_manifest[0])["src"])
    _build_respectful_cover(hero)
    print(f"  ✓ Created Crime Cover: {FRONT_JPG.name}")

    # 1. Build 25-unit shot_plan.json (17 real press/blog/PD photos + 8 forensic graphics)
    graphics_slots = [{"src": f"procedural_scene_{i+1:02d}", "license": "procedural", "scene_idx": i} for i in range(8)]
    allow_floor = len(ordered_photos) < 10
    plan = build_78s_shot_plan(
        photos=ordered_photos,
        graphics=graphics_slots,
        out_json=CASE_DIR / "shot_plan.json",
        allow_procedural_floor=allow_floor,
    )
    errs = validate_mix(plan, allow_procedural_floor=allow_floor)
    if errs:
        raise RuntimeError(f"REFUSING TO RENDER: validate_mix failed: {errs}")
    n_photos = sum(1 for s in plan if s["type"] == "photo")
    n_press = sum(1 for s in plan if s.get("license") == "press_editorial")
    print(
        f"  ✓ shot_plan.json VALIDATED: {len(plan)} units | {sum(s['dur'] for s in plan):.2f}s | "
        f"{n_photos} real photos ({n_press} press/blog) | floor_mode={allow_floor}"
    )

    g_counter = 0
    for u in plan:
        if u["type"] == "graphic":
            u["scene_idx"] = g_counter
            g_counter += 1

    # 2. Pre-probe Intel QSV once before launching threads
    ffmpeg_contract.get_fast_h264_encoder()

    # 3. Render ALL 25 units in ONE single Rust -> FFmpeg QSV pass per unit
    def _render_unit(item: Tuple[int, Dict]) -> Path:
        u_idx, unit = item
        out_u = build_dir / f"unit_{u_idx+1:02d}.mp4"
        frames = max(24, int(round(unit["dur"] * 30)))
        cap_idx = min(len(CAPTIONS_11) - 1, int((u_idx / len(plan)) * len(CAPTIONS_11)))
        cap_hi, big_num = CAPTIONS_11[cap_idx]
        show_num = big_num if (u_idx % 2 == 0) else None
        is_press = unit.get("license") == "press_editorial"
        badge = "PRESS REPORT • CASE FILE" if is_press else "CASE DOSSIER • INDIA"
        b_col = WARN_AMBER if (u_idx < 2 or is_press) else ACCENT
        credit = unit.get("attribution", "") if unit["type"] == "photo" else ""
        ov_im = _build_hud_overlay_rgba(badge, cap_hi, show_num, credit=credit, badge_color=b_col)
        ov_raw = build_dir / f"u_{u_idx+1:02d}.ov.rgba"
        ov_raw.write_bytes(ov_im.tobytes())

        if unit["type"] == "photo":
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

    # 4. 5x5 Proof Sheet covering all 25 units
    cols, rows, pw, ph = 5, 5, 216, 384
    sheet = Image.new("RGB", (cols * pw, rows * ph), BG)
    for idx in range(min(cols * rows, len(unit_mp4s))):
        ftmp = build_dir / f"pf_{idx}.jpg"
        subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(unit_mp4s[idx]), "-vframes", "1", str(ftmp)], check=True)
        with Image.open(ftmp) as pim:
            sheet.paste(pim.resize((pw, ph), Image.Resampling.LANCZOS), ((idx % cols) * pw, (idx // cols) * ph))
    sheet.save(PROOF_JPG, format="JPEG", quality=90)
    print(f"  ✓ Saved 5x5 proof sheet: {PROOF_JPG.name}")

    # 5. Concat Video & Clean Decoded Audio Concat (zero DTS warnings) + Somber Score (-14 LUFS)
    v_list = build_dir / "v_concat.txt"
    v_list.write_text("".join(f"file '{u.resolve().as_posix()}'\n" for u in unit_mp4s), encoding="utf-8")
    raw_mp4 = build_dir / "raw_video.mp4"
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(v_list), "-c", "copy", str(raw_mp4)], check=True)

    beat_files = sorted((CASE_DIR / "audio").glob("beat_*.mp3"))
    beat_durations = [_probe_duration(bf) for bf in beat_files]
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

    video_dur = 78.0
    score_mp3 = build_dir / "story_score.mp3"
    compose_story_score("ai_cosmic_thriller", beat_durations + [max(1.0, video_dur - sum(beat_durations))], score_mp3)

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

    # 6. Write Sober Multi-Source Instagram Caption Package
    _write_sober_instagram_package(used_attributions)
    print(f"\n🎉 COMPLETED {OUT_MP4.name} in {time.time() - t0:.1f}s ({OUT_MP4.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
