from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
from PIL import Image, ImageOps
from playwright.sync_api import sync_playwright

HTML_BASE_TEMPLATE = """<!DOCTYPE html>
<html lang="hi">
<head>
<meta charset="utf-8" />
<script src="assets/rough.js"></script>
<style>
  @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@600;800&family=Noto+Serif+Devanagari:wght@700&family=Inter:wght@700;900&display=swap');

  :root {
    --bg: #F5F2EB;
    --card: #EDE7DA;
    --ink: #191918;
    --accent: #D97757;
    --sage: #5B7A67;
    --slate: #3D5A80;
  }

  * { box-sizing: border-box; }
  html, body {
    margin: 0; padding: 0; width: 1080px; height: 1920px;
    background: var(--bg); color: var(--ink); overflow: hidden;
    font-family: "Noto Sans Devanagari", "Nirmala UI", sans-serif;
  }

  /* Editorial paper grain */
  .grain {
    position: fixed; inset: 0; pointer-events: none; opacity: 0.055;
    background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 200 200' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
  }

  .stage {
    position: relative; width: 1080px; height: 1920px;
    padding: 110px 72px 100px 72px; display: flex; flex-direction: column;
    justify-content: space-between; align-items: center;
  }

  .badge {
    font-size: 30px; font-weight: 800; letter-spacing: 0.08em;
    color: var(--accent); text-transform: uppercase;
    border: 3.5px solid var(--ink); border-radius: 999px;
    padding: 10px 32px; background: var(--card);
    box-shadow: 5px 5px 0 var(--ink);
    font-family: "Inter", sans-serif;
  }

  /* Hand-drawn Rough.js cartoon stage */
  #cartoon-svg {
    width: 936px; height: 860px; overflow: visible;
  }

  /* Kinetic word-emphasis caption box */
  .caption-box {
    width: 100%; min-height: 480px;
    display: flex; flex-wrap: wrap; justify-content: center; align-content: center;
    gap: 16px 20px; padding: 24px;
    background: rgba(237, 231, 218, 0.45);
    border: 3px solid rgba(25, 25, 24, 0.15);
    border-radius: 32px;
  }

  .w {
    position: relative; display: inline-block;
    font-size: 64px; font-weight: 800; line-height: 1.35;
    color: rgba(25, 25, 24, 0.22);
    transform: translateY(8px) scale(0.96);
    transition: none;
  }

  .w.spoken {
    color: var(--ink);
    transform: translateY(0) scale(1);
  }

  .w.active.style-pop {
    color: var(--accent);
    transform: translateY(-6px) scale(1.15);
    font-family: "Noto Serif Devanagari", serif;
  }

  .w.spoken.style-mark::before {
    content: ""; position: absolute; left: -10px; right: -10px;
    bottom: 6px; height: 58%; z-index: -1;
    background: rgba(217, 119, 87, 0.35); border-radius: 10px;
    transform: rotate(-1.2deg);
  }

  .w.spoken.style-underline {
    border-bottom: 8px solid var(--accent);
    padding-bottom: 2px;
  }

  .w.spoken.style-circle {
    color: var(--accent);
    border: 6px solid var(--accent);
    border-radius: 54% 46% 56% 44% / 46% 54% 44% 56%;
    padding: 0 20px;
  }
</style>
</head>
<body>
  <div class="grain"></div>
  <div class="stage">
    <div class="badge" id="topic-badge">__BADGE__</div>
    <svg id="cartoon-svg" viewBox="0 0 936 860"></svg>
    <div class="caption-box" id="captions"></div>
  </div>

<script>
  const words = __WORDS_JSON__;
  const capRoot = document.getElementById("captions");

  words.forEach((w, idx) => {
    const span = document.createElement("span");
    span.className = `w style-${w.style}`;
    span.id = `w-${idx}`;
    span.textContent = w.word;
    capRoot.appendChild(span);
  });

  const svg = document.getElementById("cartoon-svg");
  const rc = rough.svg(svg);

  function drawScene(seed) {
    svg.innerHTML = "";
    const opts = { stroke: "#191918", strokeWidth: 4.5, roughness: 2.0, seed };

    // Big warm circular backdrop
    svg.appendChild(rc.circle(468, 430, 680, {
      fill: "#EDE7DA", fillStyle: "solid", stroke: "none", seed
    }));

    __SCENE_DRAW_CODE__
  }

  window.renderAtTime = (t) => {
    const boilSeed = 10 + Math.floor(t * 7.5) % 4;
    drawScene(boilSeed);

    words.forEach((w, idx) => {
      const el = document.getElementById(`w-${idx}`);
      if (el) {
        el.classList.toggle("spoken", t >= w.start);
        el.classList.toggle("active", t >= w.start && t <= w.end);
      }
    });
  };

  window.renderAtTime(0);
</script>
</body>
</html>"""

# Scene draw codes for all 8 beats (pure SVG + Rough.js hand-drawn cartoon art)
SCENE_DRAW_CODES = {
    "hook": """
    // Lalbagh trees & green glasshouse + emerging modern tech skyscrapers
    svg.appendChild(rc.rectangle(160, 480, 240, 220, { ...opts, fill: "#5B7A67", fillStyle: "hachure", hachureGap: 12 }));
    svg.appendChild(rc.arc(280, 480, 240, 180, Math.PI, 0, true, { ...opts, fill: "#5B7A67", fillStyle: "solid" }));
    // Emerging tech skyscrapers with terracotta windows
    svg.appendChild(rc.rectangle(450, 260, 140, 440, { ...opts, fill: "#FAF9F5", fillStyle: "hachure", hachureGap: 14 }));
    svg.appendChild(rc.rectangle(630, 340, 160, 360, { ...opts, fill: "#D97757", fillStyle: "hachure", hachureGap: 12 }));
    // Ground line & playful sun
    svg.appendChild(rc.line(80, 705, 856, 705, { ...opts, strokeWidth: 6 }));
    svg.appendChild(rc.circle(760, 220, 90, { ...opts, fill: "#D97757", fillStyle: "solid" }));
    """,
    "roots": """
    // IISc heritage building clocktower & central dome
    svg.appendChild(rc.rectangle(230, 460, 476, 220, { ...opts, fill: "#FAF9F5", fillStyle: "hachure", hachureGap: 14 }));
    svg.appendChild(rc.rectangle(400, 280, 136, 180, { ...opts, fill: "#D97757", fillStyle: "hachure", hachureGap: 10 }));
    svg.appendChild(rc.arc(468, 280, 136, 140, Math.PI, 0, true, { ...opts, fill: "#D97757", fillStyle: "solid" }));
    // ISRO satellite in the sky with solar panels
    svg.appendChild(rc.rectangle(660, 160, 70, 70, { ...opts, fill: "#FAF9F5", fillStyle: "solid" }));
    svg.appendChild(rc.rectangle(590, 175, 60, 40, { ...opts, fill: "#3D5A80", fillStyle: "hachure", hachureGap: 6 }));
    svg.appendChild(rc.rectangle(740, 175, 60, 40, { ...opts, fill: "#3D5A80", fillStyle: "hachure", hachureGap: 6 }));
    svg.appendChild(rc.line(80, 680, 856, 680, { ...opts, strokeWidth: 6 }));
    """,
    "struggle": """
    // Elevated Silk Board flyover roadway with cars & yellow auto-rickshaw
    svg.appendChild(rc.line(80, 460, 856, 460, { ...opts, strokeWidth: 7 }));
    svg.appendChild(rc.line(80, 520, 856, 520, { ...opts, strokeWidth: 7 }));
    // Metro train overhead on pillars
    svg.appendChild(rc.rectangle(200, 240, 360, 90, { ...opts, fill: "#3D5A80", fillStyle: "hachure", hachureGap: 8 }));
    [260, 380, 500].forEach(px => svg.appendChild(rc.line(px, 330, px, 460, { ...opts, strokeWidth: 5 })));
    // Car & auto-rickshaw on flyover
    svg.appendChild(rc.rectangle(220, 470, 120, 45, { ...opts, fill: "#D97757", fillStyle: "solid" }));
    svg.appendChild(rc.rectangle(440, 468, 100, 48, { ...opts, fill: "#FAF9F5", fillStyle: "solid" }));
    // Traffic light with terracotta warning beacon
    svg.appendChild(rc.rectangle(720, 340, 45, 120, { ...opts, fill: "#191918", fillStyle: "solid" }));
    svg.appendChild(rc.circle(742, 370, 24, { ...opts, fill: "#D97757", fillStyle: "solid" }));
    """,
    "it_boom": """
    // Microprocessor silicon chip with copper circuit traces & Electronic city campus
    svg.appendChild(rc.rectangle(348, 280, 240, 240, { ...opts, fill: "#FAF9F5", fillStyle: "solid" }));
    svg.appendChild(rc.rectangle(388, 320, 160, 160, { ...opts, fill: "#D97757", fillStyle: "hachure", hachureGap: 8 }));
    // Silicon chip pins
    for (let i = 0; i < 4; i++) {
      svg.appendChild(rc.line(290, 320 + i * 45, 348, 320 + i * 45, { ...opts, strokeWidth: 5 }));
      svg.appendChild(rc.line(588, 320 + i * 45, 646, 320 + i * 45, { ...opts, strokeWidth: 5 }));
      svg.appendChild(rc.line(380 + i * 45, 222, 380 + i * 45, 280, { ...opts, strokeWidth: 5 }));
      svg.appendChild(rc.line(380 + i * 45, 520, 380 + i * 45, 578, { ...opts, strokeWidth: 5 }));
    }
    // Electronic City pyramid silhouette
    svg.appendChild(rc.polygon([[160, 680], [280, 520], [400, 680]], { ...opts, fill: "#5B7A67", fillStyle: "hachure", hachureGap: 10 }));
    svg.appendChild(rc.line(80, 680, 856, 680, { ...opts, strokeWidth: 6 }));
    """,
    "startups": """
    // Koramangala cafe coffee cup + code laptop + startup rocket booster
    svg.appendChild(rc.rectangle(180, 480, 240, 150, { ...opts, fill: "#FAF9F5", fillStyle: "solid" }));
    svg.appendChild(rc.rectangle(160, 630, 280, 20, { ...opts, fill: "#191918", fillStyle: "solid" }));
    // Coffee cup with steam
    svg.appendChild(rc.rectangle(470, 520, 80, 110, { ...opts, fill: "#D97757", fillStyle: "hachure", hachureGap: 8 }));
    svg.appendChild(rc.arc(555, 575, 45, 60, -Math.PI/2, Math.PI/2, false, { ...opts, strokeWidth: 4 }));
    // Startup rocket blasting off with flame
    svg.appendChild(rc.polygon([[680, 180], [630, 380], [730, 380]], { ...opts, fill: "#D97757", fillStyle: "solid" }));
    svg.appendChild(rc.polygon([[640, 380], [680, 460], [720, 380]], { ...opts, fill: "#3D5A80", fillStyle: "hachure", hachureGap: 6 }));
    svg.appendChild(rc.line(80, 680, 856, 680, { ...opts, strokeWidth: 6 }));
    """,
    "unicorns": """
    // Majestic hand-drawn cartoon Unicorn head with golden terracotta horn & 40/100 stats badge
    svg.appendChild(rc.circle(468, 430, 320, { ...opts, fill: "#FAF9F5", fillStyle: "solid" }));
    // Unicorn horn
    svg.appendChild(rc.polygon([[468, 120], [440, 280], [496, 280]], { ...opts, fill: "#D97757", fillStyle: "solid" }));
    // Snout & ear
    svg.appendChild(rc.arc(468, 450, 220, 180, 0, Math.PI, false, { ...opts, fill: "#FAF9F5" }));
    svg.appendChild(rc.polygon([[370, 240], [390, 320], [340, 310]], { ...opts, fill: "#D97757", fillStyle: "solid" }));
    // Big stats badge circle: "40+ / 100"
    svg.appendChild(rc.circle(700, 280, 130, { ...opts, fill: "#D97757", fillStyle: "solid" }));
    // Confetti sparkles
    [[200, 240], [750, 480], [220, 520]].forEach(pt => {
      svg.appendChild(rc.circle(pt[0], pt[1], 30, { ...opts, fill: "#5B7A67", fillStyle: "solid" }));
    });
    """,
    "global_hub": """
    // Smartphone QR code UPI card + world globe with arc connecting to California
    svg.appendChild(rc.circle(340, 440, 340, { ...opts, fill: "#3D5A80", fillStyle: "hachure", hachureGap: 14 }));
    // Continents / equator
    svg.appendChild(rc.arc(340, 440, 340, 160, 0, Math.PI * 2, false, { ...opts, strokeWidth: 3 }));
    // UPI Phone card
    svg.appendChild(rc.rectangle(540, 260, 240, 420, { ...opts, fill: "#FAF9F5", fillStyle: "solid" }));
    svg.appendChild(rc.rectangle(570, 320, 180, 180, { ...opts, fill: "#D97757", fillStyle: "cross-hatch", hachureGap: 12 }));
    // Data transmission arc connecting globe to phone
    svg.appendChild(rc.arc(440, 260, 260, 180, Math.PI, 0, false, { ...opts, strokeWidth: 6, stroke: "#D97757" }));
    """,
    "outro": """
    // Midnight Bangalore skyline + crescent moon + glowing laptop { code }
    svg.appendChild(rc.arc(740, 240, 110, 110, 0.4, Math.PI * 1.6, false, { ...opts, strokeWidth: 6, fill: "#D97757", fillStyle: "solid" }));
    // City silhouettes with windows
    [160, 300, 440, 580].forEach((bx, idx) => {
      const h = 260 + (idx % 2) * 120;
      svg.appendChild(rc.rectangle(bx, 680 - h, 120, h, { ...opts, fill: "#FAF9F5", fillStyle: "hachure", hachureGap: 14 }));
    });
    // Glowing laptop with { code }
    svg.appendChild(rc.rectangle(360, 520, 216, 140, { ...opts, fill: "#D97757", fillStyle: "solid" }));
    svg.appendChild(rc.rectangle(330, 660, 276, 20, { ...opts, fill: "#191918", fillStyle: "solid" }));
    svg.appendChild(rc.line(80, 680, 856, 680, { ...opts, strokeWidth: 6 }));
    """
}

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


def _probe_duration(path: Path) -> float:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return max(0.5, float(res.stdout.strip()))


def build_beat_words(text: str, dur_s: float) -> list[dict]:
    """Builds balanced word timestamps with Claude-style kinetic emphasis tags."""
    words_raw = text.split()
    total_chars = sum(len(w) for w in words_raw)
    words = []
    curr_t = 0.15
    avail_dur = max(1.0, dur_s - 0.4)

    circle_keywords = {"1909", "1985", "2010", "100", "40", "सौ", "चालीस", "upi"}
    mark_keywords = {"iisc", "isro", "hal", "इन्फ्रास्ट्रक्चर", "इलेक्ट्रॉनिक", "फ्लिपकार्ट", "स्विगी", "ज़ोमैटो", "बेंगलुरु", "इंफोसिस"}
    pop_keywords = {"टेक", "कैपिटल", "क्रांति", "यूनिकॉर्न", "यूनिकॉर्न्स", "सिलिकॉन", "वैली", "हब", "ताज", "स्टार्टअप"}
    underline_keywords = {"गार्डन", "सिटी", "वैज्ञानिक", "इंजीनियर", "सॉफ्टवेयर", "डिजिटल", "कोड"}

    for idx, w in enumerate(words_raw):
        w_dur = avail_dur * (len(w) / max(1, total_chars))
        start_t = round(curr_t, 3)
        end_t = round(curr_t + w_dur, 3)
        curr_t = end_t + 0.04

        clean = re.sub(r"[^\w\d]", "", w.lower())
        if clean in circle_keywords or clean.isdigit():
            style = "circle"
        elif clean in mark_keywords:
            style = "mark"
        elif clean in pop_keywords:
            style = "pop"
        elif clean in underline_keywords:
            style = "underline"
        else:
            style = "normal"

        words.append({
            "word": w,
            "start": start_t,
            "end": end_t,
            "style": style
        })
    return words


def render_cartoon_beat_clip(
    beat_id: str,
    text: str,
    audio_wav: Path,
    out_mp4: Path,
    fps: int = 15,
) -> Path:
    dur_s = _probe_duration(audio_wav)
    words = build_beat_words(text, dur_s)
    badge = BADGES.get(beat_id, "BENGALURU TECH STORY")
    draw_code = SCENE_DRAW_CODES.get(beat_id, SCENE_DRAW_CODES["hook"])

    rough_js = Path("assets/rough.js").read_text(encoding="utf-8")
    html = HTML_BASE_TEMPLATE
    html = html.replace('<script src="assets/rough.js"></script>', f"<script>{rough_js}</script>")
    html = html.replace("__BADGE__", badge)
    html = html.replace("__WORDS_JSON__", json.dumps(words, ensure_ascii=False))
    html = html.replace("__SCENE_DRAW_CODE__", draw_code)

    total_frames = int(round(dur_s * fps))
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    # Check for Intel QSV hardware encoding
    chk = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True)
    if "h264_qsv" in chk.stdout:
        enc_args = ["-c:v", "h264_qsv", "-global_quality", "20"]
    else:
        enc_args = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "19"]

    # Stream PNG frames directly into FFmpeg
    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "image2pipe", "-vcodec", "png", "-r", str(fps), "-i", "-",
        *enc_args, "-r", "30", "-pix_fmt", "yuv420p", "-an",
        str(out_mp4)
    ]
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--disable-gpu"])
        page = browser.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
        page.set_content(html, wait_until="networkidle")

        for f in range(total_frames):
            t = f / fps
            page.evaluate(f"window.renderAtTime({t:.4f})")
            png_bytes = page.screenshot(type="png")
            assert proc.stdin is not None
            proc.stdin.write(png_bytes)

        browser.close()

    assert proc.stdin is not None
    proc.stdin.close()
    proc.wait()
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

        sheet = Image.new("RGB", (1080, 1920), (245, 242, 235))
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
        tmp_dir.rmdir()
    return out_proof_jpg


def run_claude_editorial_pipeline(out_dir: Path) -> tuple[Path, Path]:
    t0 = time.monotonic()
    out_dir.mkdir(parents=True, exist_ok=True)
    clips_dir = out_dir / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)

    # Mastered audio directory from clean voice run
    audio_src_dir = Path("out_docu_pro/job_20261122_210941_502a6864779f/audio")
    master_audio_wav = audio_src_dir / "final_master.wav"

    beats = [
        ("hook", "एक वक्त था जब बेंगलुरु को सिर्फ गार्डन सिटी कहा जाता था, फिर यह भारत का टेक कैपिटल कैसे बन गया?"),
        ("roots", "1909 में IISc और बाद में ISRO व HAL ने इस शहर को देश के सबसे कुशल वैज्ञानिक और इंजीनियर दिए।"),
        ("struggle", "भयानक ट्रैफिक जाम और ग्लोबल कॉम्पिटिशन हर साल इस शहर के इन्फ्रास्ट्रक्चर की कड़ी परीक्षा लेते हैं।"),
        ("it_boom", "इसके बावजूद 1985 में टेक्सास इंस्ट्रूमेंट्स और इंफोसिस ने इलेक्ट्रॉनिक सिटी में सॉफ्टवेयर क्रांति की नींव रखी।"),
        ("startups", "2010 के बाद फ्लिपकार्ट, स्विगी और ज़ोमैटो जैसी कंपनियों ने लोकल कोड लिखकर बड़े यूनिकॉर्न खड़े किए।"),
        ("unicorns", "आज भारत के 100 से ज्यादा यूनिकॉर्न्स में से 40 से अधिक इसी शहर की गलियों और कैफे से शुरू हुए हैं।"),
        ("global_hub", "UPI और डिजिटल इन्फ्रास्ट्रक्चर की बदौलत आज बेंगलुरु सिलिकॉन वैली को सीधी टक्कर देने वाला ग्लोबल हब है।"),
        ("outro", "सड़कों पर ट्रैफिक भले ही रुका हो, लेकिन यहां हर मिनट नया कोड लिखा जा रहा है। क्या कोई शहर यह ताज छीन पाएगा?"),
    ]

    print("\n[CLAUDE EDITORIAL START] 8 Cartoon Beats | Zero Real Photos | Rough.js Ink Aesthetics")

    # Render each beat's cartoon clip in parallel across 4 worker threads
    render_tasks = []
    for idx, (b_id, text) in enumerate(beats):
        b_audio = audio_src_dir / f"{idx:02d}_{b_id}_pro.wav"
        b_clip = clips_dir / f"{idx:02d}_{b_id}_editorial.mp4"
        render_tasks.append((b_id, text, b_audio, b_clip))

    print(f"[Claude Editorial] Rendering 8 hand-drawn cartoon clips with Playwright Chromium...")
    with ThreadPoolExecutor(max_workers=4) as pool:
        rendered_clips = list(pool.map(lambda t: render_cartoon_beat_clip(t[0], t[1], t[2], t[3], fps=15), render_tasks))

    # Stitch clips with stream-copy and mux with final mastered audio
    concat_txt = out_dir / "concat.txt"
    concat_txt.write_text("".join(f"file '{c.resolve().as_posix()}'\n" for c in rendered_clips), encoding="utf-8")

    master_mp4 = out_dir / "Bengaluru_Tech_Story_Hindi_ClaudeEditorial_Master.mp4"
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

    proof_jpg = out_dir / "Bengaluru_Tech_Story_Hindi_ClaudeEditorial_Proof.jpg"
    generate_proof_sheet(master_mp4, proof_jpg)

    elapsed = time.monotonic() - t0
    final_dur = _probe_duration(master_mp4)
    print(f"\n[DONE] Rendered Claude Editorial Short in {elapsed:.1f}s!")
    print(f"       Master Video: {master_mp4} ({final_dur:.2f}s)")
    print(f"       Contact Proof: {proof_jpg}")
    return master_mp4, proof_jpg


if __name__ == "__main__":
    out_dir = Path("out_claude_editorial")
    run_claude_editorial_pipeline(out_dir)
