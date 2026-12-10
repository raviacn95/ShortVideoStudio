"""Burn captions into a vertical render inside the safe zone, and mux the soundtrack.

The stock burn_captions.py only composites the bottom 26% of the frame, which on a phone sits
under the app's title and buttons. Runs in the engine's interpreter:

    python burn_safe.py <engine scripts dir> <project> <video> <audio> <style> <out>
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys

# How far each style is lifted from where the engine draws it, as a fraction of the height.
LIFT = {"highlighter": 0.22, "redbar": 0.19, "paper": 0.19}


def main(argv: list[str]) -> None:
    scripts, project, video, audio, style, out = argv
    sys.path.insert(0, scripts)
    import numpy as np
    from captions import Captions

    proj = pathlib.Path(project)
    timing = json.loads((proj / "audio" / "timing.json").read_text(encoding="utf-8"))
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=width,height,r_frame_rate", "-of", "json", video],
                           capture_output=True, text=True, check=True)
    stream = json.loads(probe.stdout)["streams"][0]
    width, height = stream["width"], stream["height"]
    num, den = map(int, stream["r_frame_rate"].split("/"))
    fps = num / den
    captions = Captions(style, width, height, timing, str(proj / "fonts"))
    lift = int(height * LIFT[style])

    decode = subprocess.Popen(["ffmpeg", "-v", "error", "-i", video, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                              stdout=subprocess.PIPE)
    encode = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                               "-s", f"{width}x{height}", "-r", str(fps), "-i", "-", "-i", audio,
                               "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                               "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
                               "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    size = width * height * 3
    index = 0
    while len(buffer := decode.stdout.read(size)) == size:
        frame = np.frombuffer(buffer, np.uint8).reshape(height, width, 3)
        layer = captions.layer(index / fps)
        if layer is not None:
            frame = frame.copy()
            band = layer[lift:]
            alpha = band[:, :, 3:4].astype(np.float32) / 255.0
            target = frame[: height - lift]
            frame[: height - lift] = np.clip(target * (1 - alpha) + band[:, :, :3], 0, 255).astype(np.uint8)
        encode.stdin.write(frame.tobytes())
        index += 1
    encode.stdin.close()
    if encode.wait() or decode.wait():
        raise SystemExit("burn_safe: ffmpeg failed")
    print(f"captions burned: {out} ({index} frames)")


if __name__ == "__main__":
    main(sys.argv[1:])
