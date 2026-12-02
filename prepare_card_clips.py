import subprocess
from pathlib import Path

out_dir = Path("v7/assets/vaibhav")
cards = [
    "card_01_hook",
    "card_02_scoreboard",
    "card_03_sacrifice",
    "card_04_rise",
    "card_05_records",
    "card_06_punchline"
]

for c in cards:
    src_png = out_dir / f"{c}.png"
    out_mp4 = out_dir / f"clip_{c}.mp4"
    dur = 6.0
    frames = int(dur * 30)
    vf = (
        f"scale=1200:2133:force_original_aspect_ratio=increase,"
        f"zoompan=z='1.0+0.06*(on/{frames})':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30,"
        f"setsar=1,format=yuv420p"
    )
    cmd = [
        "ffmpeg", "-y", "-loop", "1", "-i", str(src_png),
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
    print(f"Rendered clip_{c}.mp4: {out_mp4.stat().st_size} bytes")
