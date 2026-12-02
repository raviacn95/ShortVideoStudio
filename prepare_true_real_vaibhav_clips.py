import subprocess
from pathlib import Path
import cv2
import numpy as np

out_dir = Path("v7/assets/vaibhav")

clips_plan = [
    ("frame_01_vaibhav_hero.jpg", "clip_01_vaibhav_hero.mp4", 7.0, "1.02+0.12*(on/{frames})", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"),
    ("frame_02_vaibhav_modi.jpg", "clip_02_vaibhav_modi.mp4", 7.0, "1.05", "iw*0.12*(on/{frames})", "ih/2-(ih/zoom/2)"),
    ("frame_03_father_sanjiv.jpg", "clip_03_father_sanjiv.mp4", 7.0, "1.02+0.09*(on/{frames})", "iw/2-(iw/zoom/2)", "ih*0.35-(ih/zoom/2)"),
    ("frame_05_father_vaibhav.jpg", "clip_05_father_vaibhav.mp4", 7.0, "1.04", "iw*0.12*(on/{frames})", "ih*0.35-(ih/zoom/2)"),
    ("frame_07_vaibhav_record.jpg", "clip_07_vaibhav_record.mp4", 7.0, "1.01+0.06*(on/{frames})", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"),
    ("frame_09_parents.jpg", "clip_09_parents.mp4", 7.0, "1.02+0.08*(on/{frames})", "iw/2-(iw/zoom/2)", "ih*0.35-(ih/zoom/2)"),
    ("frame_10_vaibhav_portrait.jpg", "clip_10_vaibhav_finale.mp4", 7.0, "1.02+0.15*(on/{frames})", "iw/2-(iw/zoom/2)", "ih*0.40-(ih/zoom/2)"),
]

for src_name, dst_name, dur, z_expr, x_expr, y_expr in clips_plan:
    src = out_dir / src_name
    dst = out_dir / dst_name
    frames = int(dur * 30)
    
    z_expr_eval = z_expr.replace("{frames}", str(frames))
    x_expr_eval = x_expr.replace("{frames}", str(frames))
    y_expr_eval = y_expr.replace("{frames}", str(frames))
    
    vf = (
        f"scale=1200:2133:force_original_aspect_ratio=increase,"
        f"zoompan=z='{z_expr_eval}':d={frames}:x='{x_expr_eval}':y='{y_expr_eval}':s=1080x1920:fps=30,"
        f"eq=contrast=1.06:saturation=1.05:brightness=0.01,"
        f"setsar=1,format=yuv420p"
    )
    cmd = [
        "ffmpeg", "-y", "-loop", "1", "-i", str(src),
        "-vf", vf, "-t", str(dur), "-r", "30",
        "-c:v", "h264_qsv", "-global_quality", "20",
        "-an", str(dst)
    ]
    res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if res.returncode != 0:
        cmd[cmd.index("h264_qsv")] = "libx264"
        cmd[cmd.index("-global_quality")] = "-crf"
        cmd.extend(["-preset", "ultrafast"])
        subprocess.run(cmd, check=True)
    
    # Gate-I motion check
    cap = cv2.VideoCapture(str(dst))
    tot = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.set(cv2.CAP_PROP_POS_FRAMES, 5)
    _, f1 = cap.read()
    cap.set(cv2.CAP_PROP_POS_FRAMES, tot - 10)
    _, f2 = cap.read()
    cap.release()
    diff = float(np.abs(f2.astype(np.float32) - f1.astype(np.float32)).mean())
    luma = float(f1.mean())
    print(f"Rendered {dst_name}: size={dst.stat().st_size//1024}KB, frames={tot}, diff={diff:.2f}, luma={luma:.1f}")
