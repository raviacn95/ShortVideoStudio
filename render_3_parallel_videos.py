from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import time
from PIL import Image, ImageDraw, ImageOps
from playwright.sync_api import sync_playwright

artifact_dir = Path(r"C:\Users\ravir\.gemini\antigravity\brain\ea808f76-223e-427a-98b1-6cfc596c8c94")
workspace_dir = Path(r"c:\Users\ravir\OneDrive\Music\ShortVideoStudio")

VIDEOS_CONFIG = {
    "wings": {
        "title": "Why fuel is stored in airplane wings",
        "badge_color": "linear-gradient(135deg, #0284C7, #0369A1)",
        "badge_dot": "#38BDF8",
        "hl_color": "#38BDF8",
        "hl_border": "#0284C7",
        "master_mp4_name": "Why_Fuel_Is_Stored_In_Wings_Hindi_Master.mp4",
        "proof_name": "Why_Fuel_Is_Stored_In_Wings_Hindi_Proof.jpg",
        "beats": [
            ("wing_01_hook", "A380 • 250 टन ईंधन", "एक A380 विमान में 250 टन से भी ज़्यादा ईंधन इसके पंखों में भरा जाता है...", ["250 टन", "पंखों में"], "zoom_in"),
            ("wing_02_hollow", "THE WING IS THE TANK", "पंख अंदर से खोखले और सील होते हैं, यानी पंख खुद ही एक विशाल फ्यूल टैंक है...", ["खोखले", "विशाल फ्यूल टैंक"], "pan_right"),
            ("wing_03_relief", "WING RELIEF • विंग रिलीफ", "हवा का लिफ्ट पंखों को ऊपर मोड़ता है और ईंधन नीचे दबाता है, जिसे विंग रिलीफ कहते हैं...", ["लिफ्ट", "विंग रिलीफ"], "pan_up"),
            ("wing_04_balance", "CENTRE OF GRAVITY • संतुलन", "पंख सेंटर ऑफ ग्रेविटी के पास होते हैं, इसलिए ईंधन जलने पर भी संतुलन बना रहता है...", ["सेंटर ऑफ ग्रेविटी", "संतुलन"], "zoom_in"),
            ("wing_05_safety", "CABIN SAFETY • सुरक्षा", "पंख पैसेंजर केबिन से काफी दूर होते हैं, जो किसी भी आपात स्थिति में सबसे सुरक्षित है...", ["केबिन से काफी दूर", "सुरक्षित"], "pan_left"),
            ("wing_06_drain", "DRAIN ORDER • बर्निंग क्रम", "ज़्यादातर विमान पहले सेंटर टैंक का ईंधन खर्च करते हैं, ताकि पंखों में वज़न बना रहे...", ["सेंटर टैंक", "वज़न बना रहे"], "zoom_out"),
            ("wing_07_coolant", "FUEL = COOLANT • कूलेंट", "ईंधन कूलेंट का काम भी करता है—गर्म इंजन ऑयल और हाइड्रॉलिक फ्लूइड इसी से ठंडे होते हैं...", ["कूलेंट", "ठंडे होते हैं"], "pan_right"),
            ("wing_08_freeze", "-47°C FREEZE WATCH", "माइनस 56 डिग्री की ठंड में ईंधन का तापमान माइनस 47 के करीब पहुंच सकता है...", ["माइनस 47", "मॉनिटर"], "pan_up"),
            ("wing_09_outro", "FOLLOW FOR MORE", "मशीनों के ऐसे ही छिपे हुए साइंस के लिए अभी फॉलो करें!", ["छिपे हुए साइंस", "फॉलो करें"], "zoom_in"),
        ]
    },
    "windows": {
        "title": "Why airplane windows have holes",
        "badge_color": "linear-gradient(135deg, #0EA5E9, #0284C7)",
        "badge_dot": "#7DD3FC",
        "hl_color": "#7DD3FC",
        "hl_border": "#0EA5E9",
        "master_mp4_name": "Why_Airplane_Windows_Have_Holes_Hindi_Master.mp4",
        "proof_name": "Why_Airplane_Windows_Have_Holes_Hindi_Proof.jpg",
        "beats": [
            ("win_01_hook", "विंडो का रहस्य • BREATHER HOLE", "खिड़की में बना यह छोटा सा छेद चुपचाप आपकी जान बचा रहा है...", ["छोटा सा छेद", "जान बचा रहा है"], "zoom_in"),
            ("win_02_panes", "3 PANES • तीन परतें", "विमान की खिड़की में तीन परतें होती हैं—आउटर, मिडिल और इनर...", ["तीन परतें", "आउटर, मिडिल, इनर"], "pan_right"),
            ("win_03_pressure", "8 PSI • केबिन प्रेशर", "35,000 फीट की ऊंचाई पर प्रेशराइज्ड केबिन खिड़की पर 8 पाउंड का भारी दबाव डालता है...", ["35,000 फीट", "8 पाउंड"], "pan_up"),
            ("win_04_hole_load", "OUTER PANE = STRUCTURE", "छेद से हवा निकलकर सारा मुख्य दबाव सबसे मजबूत बाहरी शीशे पर डालती है...", ["मुख्य दबाव", "बाहरी शीशा"], "zoom_in"),
            ("win_05_failsafe", "FAIL-SAFE • बैकअप सुरक्षा", "मिडिल पेन एक बैकअप है—अगर बाहरी शीशे में दरार आए, तो यह तुरंत दबाव संभाल लेता है...", ["बैकअप", "दरार"], "pan_left"),
            ("win_06_scratch", "SCRATCH GUARD • स्क्रैच गार्ड", "अंदर का प्लास्टिक शीशा सिर्फ एक स्क्रैच गार्ड है, ताकि असली खिड़की सुरक्षित रहे...", ["स्क्रैच गार्ड", "असली खिड़की"], "pan_right"),
            ("win_07_moisture", "FROST DOT • बर्फ की बिंदी", "यह छेद नमी को बाहर निकालता है ताकि धुंध न जमे—बर्फ की बिंदी इसी छेद पर बनती है...", ["नमी", "बर्फ की बिंदी"], "zoom_out"),
            ("win_08_comet", "COMET 1950s • गोल बनाम चौकोर", "1950 के दशक में कोमेट विमानों की चौकोर खिड़कियों के कोनों पर क्रैक आने से हादसे हुए...", ["चौकोर खिड़कियों", "क्रैक"], "pan_up"),
            ("win_09_outro", "FOLLOW FOR MORE", "अगली बार जब आप उड़ान भरेंगे, तो खिड़की का यह छेद जरूर देखना। फॉलो करें!", ["छेद जरूर देखना", "फॉलो करें"], "zoom_in"),
        ]
    },
    "birds": {
        "title": "Why birds don't get electrocuted",
        "badge_color": "linear-gradient(135deg, #EAB308, #CA8A04)",
        "badge_dot": "#FEF08A",
        "hl_color": "#FACC15",
        "hl_border": "#CA8A04",
        "master_mp4_name": "Why_Birds_Dont_Get_Electrocuted_Hindi_Master.mp4",
        "proof_name": "Why_Birds_Dont_Get_Electrocuted_Hindi_Proof.jpg",
        "beats": [
            ("bird_01_hook", "100,000 VOLTS • हाई वोल्टेज", "एक पक्षी एक लाख वोल्ट के तार पर बैठकर भी बिल्कुल सुरक्षित रहता है...", ["एक लाख वोल्ट", "सुरक्षित"], "zoom_in"),
            ("bird_02_voltage", "NO DIFFERENCE = NO FLOW", "बिजली तभी बहती है जब दो पॉइंट्स के बीच वोल्टेज का अंतर हो, जैसे पानी ढलान पर बहता है...", ["वोल्टेज का अंतर", "ढलान"], "pan_right"),
            ("bird_03_same_wire", "SAME VOLTAGE • समान वोल्टेज", "पक्षी के दोनों पैर एक ही तार पर होते हैं—समान वोल्टेज होने से कोई करंट नहीं बहता...", ["एक ही तार", "कोई करंट नहीं"], "pan_up"),
            ("bird_04_resistance", "LEAST RESISTANCE • कम प्रतिरोध", "धातु का तार शरीर की तुलना में बिजली को आसानी से रास्ता देता है, इसलिए करंट तार में ही रहता है...", ["धातु का तार", "करंट तार में ही"], "zoom_in"),
            ("bird_05_ground", "NO GROUND PATH • अर्थिंग नहीं", "पक्षी भले ही एक लाख वोल्ट पर हो, लेकिन जमीन से न जुड़े होने से सर्किट पूरा नहीं होता...", ["जमीन से न जुड़े", "सर्किट"], "pan_left"),
            ("bird_06_danger", "TWO POINTS = DANGER • खतरा", "खतरा तब होता है जब कोई बड़ा पक्षी एक साथ दो तारों को या खंभे को छू ले...", ["दो तारों को छू ले", "खतरा"], "zoom_out"),
            ("bird_07_spacing", "1.5M SAFE SPACING • सुरक्षित दूरी", "बिजली कंपनियाँ तारों के बीच डेढ़ मीटर की दूरी रखती हैं ताकि पंख दोनों तारों को न छुएं...", ["डेढ़ मीटर की दूरी", "पंख"], "pan_right"),
            ("bird_08_linemen", "FARADAY SUIT • लाइनमैन", "लाइनमैन भी इसी ट्रिक का उपयोग कर कंडक्टिव सूट में हेलीकॉप्टर से लाइव लाइन पर काम करते हैं...", ["कंडक्टिव सूट", "हेलीकॉप्टर"], "pan_up"),
            ("bird_09_outro", "FOLLOW FOR MORE", "साइंस के ऐसे ही दिलचस्प रहस्यों के लिए फॉलो करें, और इसे कभी खुद न आजमाएं!", ["दिलचस्प रहस्यों", "फॉलो करें"], "zoom_in"),
        ]
    }
}


def _probe_duration(path: Path) -> float:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return max(0.5, float(res.stdout.strip()))


def apply_scrim_and_overscan(src_path: Path, out_path: Path, target_w: int = 1166, target_h: int = 2074) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src_path) as im:
        im = ImageOps.fit(im.convert("RGBA"), (target_w, target_h), method=Image.Resampling.LANCZOS)
        scrim = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(scrim)
        grad_start_y = int(target_h * 0.68)
        grad_height = target_h - grad_start_y

        for y in range(grad_start_y, target_h):
            prog = (y - grad_start_y) / float(grad_height)
            alpha = int(195 * (prog ** 1.35))
            draw.line([(0, y), (target_w, y)], fill=(8, 14, 20, alpha))

        combined = Image.alpha_composite(im, scrim)
        combined.convert("RGB").save(out_path, format="JPEG", quality=95)
    return out_path


def render_caption_png(badge: str, text: str, highlights: list[str], badge_bg: str, dot_color: str, hl_color: str, hl_border: str, out_png: Path, page) -> Path:
    out_png.parent.mkdir(parents=True, exist_ok=True)
    formatted = text
    for kw in highlights:
        formatted = formatted.replace(kw, f'<span class="hl">{kw}</span>')

    html = f"""<!DOCTYPE html>
<html lang="hi">
<head>
<meta charset="utf-8" />
<style>
  @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@700;800;900&family=Inter:wght@800;900&display=swap');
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
    font-family: 'Noto Sans Devanagari', 'Inter', system-ui, sans-serif;
  }}
  .card {{
    width: 940px;
    background: rgba(10, 18, 28, 0.88);
    backdrop-filter: blur(28px);
    border: 2px solid rgba(56, 189, 248, 0.35);
    border-radius: 28px;
    padding: 24px 34px 28px 34px;
    box-shadow: 0 16px 48px rgba(0,0,0,0.6), inset 0 1px 0 rgba(255,255,255,0.15);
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
    background: {badge_bg};
    color: #FFFFFF;
    font-size: 19px;
    font-weight: 900;
    letter-spacing: 1.2px;
    padding: 6px 18px;
    border-radius: 999px;
    box-shadow: 0 4px 14px rgba(0,0,0,0.3);
  }}
  .dot {{
    width: 8px; height: 8px;
    border-radius: 50%;
    background: {dot_color};
    box-shadow: 0 0 8px {dot_color};
  }}
  .caption-text {{
    color: #F8FAFC;
    font-size: 35px;
    font-weight: 800;
    line-height: 1.38;
    letter-spacing: -0.2px;
    margin: 0;
    text-shadow: 0 2px 8px rgba(0,0,0,0.8);
  }}
  .hl {{
    color: {hl_color};
    background: rgba(255,255,255,0.08);
    border-bottom: 3px solid {hl_border};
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
    <p class="caption-text">{formatted}</p>
  </div>
</body>
</html>"""
    page.set_content(html, wait_until="networkidle")
    page.screenshot(path=str(out_png), omit_background=True)
    return out_png


def build_motion_clip(scrim: Path, cap_png: Path, duration: float, pan: str, out_mp4: Path) -> Path:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    frames = max(1, int(round(duration * 30.0)))

    if pan == "pan_right":
        x_expr = f"'min(86, t*(86/{duration}))'"
        crop_filter = f"crop=1080:1920:x={x_expr}:y=30"
    elif pan == "pan_left":
        x_expr = f"'max(0, 86 - t*(86/{duration}))'"
        crop_filter = f"crop=1080:1920:x={x_expr}:y=30"
    elif pan == "pan_up":
        y_expr = f"'min(70, t*(70/{duration}))'"
        crop_filter = f"crop=1080:1920:x=43:y={y_expr}"
    elif pan == "zoom_in":
        crop_filter = (
            f"scale=eval=frame:w='1166*(1+0.07*t/{duration})':h='2074*(1+0.07*t/{duration})',"
            f"crop=1080:1920:(in_w-1080)/2:(in_h-1920)/2"
        )
    elif pan == "zoom_out":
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
        "-i", str(scrim),
        "-i", str(cap_png),
        "-filter_complex", filter_complex,
        "-map", "[vout]",
        "-c:v", "h264_qsv",
        "-b:v", "5000k",
        "-preset", "veryfast",
        "-r", "30",
        "-t", f"{duration:.3f}",
        "-pix_fmt", "nv12",
        str(out_mp4),
    ]

    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError:
        cmd[cmd.index("h264_qsv")] = "libx264"
        cmd[cmd.index("nv12")] = "yuv420p"
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    return out_mp4


def generate_proof_sheet(images: list[Path], out_jpg: Path) -> Path:
    w, h = 360, 640
    cols = 3
    rows = (len(images) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w, rows * h), (10, 18, 28))
    for idx, p in enumerate(images):
        with Image.open(p) as im:
            thumb = ImageOps.fit(im.convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
            sheet.paste(thumb, ((idx % cols) * w, (idx // cols) * h))
    sheet.save(out_jpg, format="JPEG", quality=90)
    return out_jpg


def produce_single_video(vkey: str, cfg: dict):
    t0 = time.monotonic()
    vdir = Path(f"out_parallel_videos/{vkey}")
    audio_dir = vdir / "audio"
    scrim_dir = vdir / "scrims"
    caption_dir = vdir / "captions"
    clips_dir = vdir / "clips"
    scrim_dir.mkdir(exist_ok=True, parents=True)
    caption_dir.mkdir(exist_ok=True, parents=True)
    clips_dir.mkdir(exist_ok=True, parents=True)

    print(f"\n>> [Video Production] Processing '{cfg['title']}'...")
    shot_items = []
    proof_images = []

    # 1. Scrims & timing
    for bid, badge, text, hls, pan in cfg["beats"]:
        audio_stem = audio_dir / f"{bid}.wav"
        dur = _probe_duration(audio_stem)
        img_src = artifact_dir / f"{bid}.jpg"
        proof_images.append(img_src)
        scrim_path = scrim_dir / f"{bid}_scrim.jpg"
        apply_scrim_and_overscan(img_src, scrim_path)

        shot_items.append({
            "bid": bid,
            "badge": badge,
            "text": text,
            "hls": hls,
            "pan": pan,
            "duration": dur,
            "scrim_path": scrim_path,
        })

    # 2. Captions
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 980, "height": 380})
        for item in shot_items:
            cap_png = caption_dir / f"{item['bid']}_cap.png"
            render_caption_png(
                badge=item["badge"],
                text=item["text"],
                highlights=item["hls"],
                badge_bg=cfg["badge_color"],
                dot_color=cfg["badge_dot"],
                hl_color=cfg["hl_color"],
                hl_border=cfg["hl_border"],
                out_png=cap_png,
                page=page,
            )
            item["caption_png"] = cap_png
        browser.close()

    # 3. Clips (QSV encoded)
    clip_paths = []
    for item in shot_items:
        out_mp4 = clips_dir / f"{item['bid']}.mp4"
        build_motion_clip(
            scrim=item["scrim_path"],
            cap_png=item["caption_png"],
            duration=item["duration"],
            pan=item["pan"],
            out_mp4=out_mp4,
        )
        clip_paths.append(out_mp4)

    # 4. Stream concat & mux
    concat_txt = vdir / "concat_subshots.txt"
    with open(concat_txt, "w", encoding="utf-8") as f:
        for cp in clip_paths:
            f.write(f"file '{cp.resolve().as_posix()}'\n")

    master_mp4 = vdir / cfg["master_mp4_name"]
    master_audio = audio_dir / "final_master.wav"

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

    proof_jpg = vdir / cfg["proof_name"]
    generate_proof_sheet(proof_images, proof_jpg)

    # Copy to workspace root and brain artifact dir
    root_mp4 = workspace_dir / cfg["master_mp4_name"]
    root_proof = workspace_dir / cfg["proof_name"]
    brain_mp4 = artifact_dir / cfg["master_mp4_name"]
    brain_proof = artifact_dir / cfg["proof_name"]

    for src, dst in [(master_mp4, root_mp4), (master_mp4, brain_mp4), (proof_jpg, root_proof), (proof_jpg, brain_proof)]:
        dst.write_bytes(src.read_bytes())

    t_total = time.monotonic() - t0
    dur = _probe_duration(root_mp4)
    print(f"  ✓ [DONE] '{cfg['title']}' rendered in {t_total:.1f}s | Duration: {dur:.1f}s | {root_mp4.name}")
    return root_mp4, root_proof


def main():
    print("="*75)
    print(" PARALLEL VIDEO RENDERING (INTEL QSV + PLAYWRIGHT + HARFBUZZ DEVANAGARI)")
    print(" 3 Videos: Airplane Wings | Window Holes | Bird Electrocution")
    print("="*75)
    t_global = time.monotonic()

    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(produce_single_video, k, v) for k, v in VIDEOS_CONFIG.items()]
        results = [f.result() for f in futures]

    print("\n" + "="*75)
    print(f" ALL 3 VIDEOS SUCCESSFULLY GENERATED IN {time.monotonic() - t_global:.1f} SECONDS!")
    print("="*75)


if __name__ == "__main__":
    main()
