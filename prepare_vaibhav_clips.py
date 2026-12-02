import subprocess
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageOps

out_dir = Path("v7/assets/vaibhav")
src_portrait = out_dir / "vaibhav_suryavanshi_meets_pm_modi.jpg"
out_portrait_mp4 = out_dir / "clip_vaibhav_portrait.mp4"

# 1. Build a studio-graded 1080x1920 portrait image of Vaibhav
with Image.open(src_portrait) as im:
    # Crop tightly to face/chest
    w_src, h_src = im.size
    face = im.crop((0, 0, int(w_src * 0.90), int(h_src * 0.88)))
    face_fit = ImageOps.fit(face.convert("RGB"), (1080, 1920), method=Image.Resampling.LANCZOS)
    face_fit.save(out_dir / "vaibhav_portrait_1080.jpg", quality=95)

# Render moving clip with gentle zoompan
dur = 6.0
frames = int(dur * 30)
vf = (
    f"scale=1200:2133:force_original_aspect_ratio=increase,"
    f"zoompan=z='1.02+0.08*(on/{frames})':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30,"
    f"eq=contrast=1.12:saturation=1.08:brightness=0.01,"
    f"setsar=1,format=yuv420p"
)

cmd = [
    "ffmpeg", "-y", "-loop", "1", "-i", str(out_dir / "vaibhav_portrait_1080.jpg"),
    "-vf", vf, "-t", str(dur), "-r", "30",
    "-c:v", "h264_qsv", "-global_quality", "19",
    "-an", str(out_portrait_mp4)
]
try:
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
except Exception:
    cmd[cmd.index("h264_qsv")] = "libx264"
    cmd.extend(["-preset", "ultrafast"])
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

cap = cv2.VideoCapture(str(out_portrait_mp4))
tot = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
cap.set(cv2.CAP_PROP_POS_FRAMES, 5)
_, f1 = cap.read()
cap.set(cv2.CAP_PROP_POS_FRAMES, tot - 10)
_, f2 = cap.read()
cap.release()
diff = float(np.abs(f2.astype(np.float32) - f1.astype(np.float32)).mean())
print(f"Rendered {out_portrait_mp4.name}: size={out_portrait_mp4.stat().st_size} bytes, Gate-I diff={diff:.2f}")
