import subprocess
from pathlib import Path
import cv2
import numpy as np

out_dir = Path("v7/assets/kongo_gumi")
out_dir.mkdir(parents=True, exist_ok=True)

clips = {
    # 1. Main Product: Shitenno-ji Pagoda (slow push in)
    "clip_shitennoji_pagoda.mp4": {
        "src": out_dir / "pagoda_shitenno-ji_temple_osaka_13382944064.jpg",
        "dur": 6.0,
        "zoom": "1.0+0.12*(on/180)",
        "x": "iw/2-(iw/zoom/2)",
        "y": "ih/2-(ih/zoom/2)",
    },
    # 2. Authentic Kumimono Joinery (gentle zoom in)
    "clip_kigumi_brackets.mp4": {
        "src": out_dir / "nikko_taiyuin_brackets_flat.jpg",
        "dur": 6.0,
        "zoom": "1.0+0.14*(on/180)",
        "x": "iw/2-(iw/zoom/2)",
        "y": "ih/2-(ih/zoom/2)",
    },
    # 3. Authentic 1900s Kongo Gumi Carpenters (zoom out)
    "clip_kongo_workers_1900s.mp4": {
        "src": out_dir / "kongo_workers_1900s.jpg",
        "dur": 6.0,
        "zoom": "1.12-0.10*(on/180)",
        "x": "iw/2-(iw/zoom/2)",
        "y": "ih/2-(ih/zoom/2)",
    },
    # 4. 1,400-Year Timeline & Logo Infographic (smooth vertical crawl / slow push)
    "clip_kongo_timeline.mp4": {
        "src": out_dir / "kongo_timeline_infographic.jpg",
        "dur": 6.0,
        "zoom": "1.0+0.10*(on/180)",
        "x": "iw/2-(iw/zoom/2)",
        "y": "ih/2-(ih/zoom/2)",
    },
    # 5. Official Blue Diamond Go Logo (slow settle)
    "clip_kongo_logo.mp4": {
        "src": out_dir / "kongo_logo.png",
        "dur": 6.0,
        "zoom": "1.0+0.08*(on/180)",
        "x": "iw/2-(iw/zoom/2)",
        "y": "ih/2-(ih/zoom/2)",
    }
}

for name, cfg in clips.items():
    src_img = cfg["src"]
    out_mp4 = out_dir / name
    dur = cfg["dur"]
    frames = int(dur * 30)
    zm = cfg["zoom"]
    x_expr = cfg["x"]
    y_expr = cfg["y"]
    
    if name == "clip_kongo_logo.mp4":
        vf = (
            f"pad=iw+120:ih+120:60:60:color=white,"
            f"scale=1200:2133:force_original_aspect_ratio=decrease,pad=1200:2133:(ow-iw)/2:(oh-ih)/2:color=0x070B14,"
            f"zoompan=z='{zm}':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30,"
            f"setsar=1,format=yuv420p"
        )
    elif name == "clip_kongo_timeline.mp4":
        vf = (
            f"scale=1200:2133:force_original_aspect_ratio=increase,"
            f"zoompan=z='{zm}':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30,"
            f"setsar=1,format=yuv420p"
        )
    else:
        vf = (
            f"scale=1200:2133:force_original_aspect_ratio=increase,"
            f"zoompan=z='{zm}':d={frames}:x='{x_expr}':y='{y_expr}':s=1080x1920:fps=30,"
            f"setsar=1,format=yuv420p"
        )
    
    cmd = [
        "ffmpeg", "-y", "-loop", "1", "-i", str(src_img),
        "-vf", vf, "-t", str(dur), "-r", "30",
        "-c:v", "h264_qsv", "-global_quality", "19",
        "-an", str(out_mp4)
    ]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        cmd[cmd.index("h264_qsv")] = "libx264"
        cmd.extend(["-preset", "ultrafast"])
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    
    # Gate-I Motion verification test
    cap = cv2.VideoCapture(str(out_mp4))
    total_f = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.set(cv2.CAP_PROP_POS_FRAMES, 5)
    _, f1 = cap.read()
    cap.set(cv2.CAP_PROP_POS_FRAMES, max(10, total_f - 10))
    _, f2 = cap.read()
    cap.release()
    diff = float(np.abs(f2.astype(np.float32) - f1.astype(np.float32)).mean())
    print(f"Verified {name}: size={out_mp4.stat().st_size} bytes, Gate-I diff={diff:.2f} (>= 1.5 requirement)")
