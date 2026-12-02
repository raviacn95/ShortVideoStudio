from __future__ import annotations

from pathlib import Path

from studio.ffmpeg import run
from studio.visuals.frame import encode


def make_still(path: Path, width: int, height: int, color: str, accent: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    c0 = color.lstrip("#")
    c1 = accent.lstrip("#")
    run([
        "-f", "lavfi",
        "-i", f"color=c=0x{c1}:s={width}x{height}:d=0.04",
        "-vf", f"drawbox=x=iw/10:y=ih/6:w=iw*4/5:h=ih*2/3:color=0x{c0}:t=fill",
        "-frames:v", "1",
        str(path),
    ])


def kenburns(still: Path, dest: Path, seconds: float, width: int, height: int, fps: int, zoom: float, quality: str = "draft") -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    frames = max(int(round(seconds * fps)), fps)
    z = min(max(zoom, 1.02), 1.25)
    vf = (
        f"scale={width * 2}:{height * 2},"
        f"zoompan=z='min(zoom+0.0012,{z})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps={fps},"
        "format=yuv420p"
    )
    try:
        run([
            "-loop", "1", "-i", str(still),
            "-vf", vf,
            "-t", f"{seconds:.3f}",
            "-r", str(fps),
            "-an", *encode(quality),
            str(dest),
        ])
    except Exception:
        run([
            "-f", "lavfi",
            "-i", f"color=c=0x333333:s={width}x{height}:d={seconds:.3f}:r={fps}",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an",
            str(dest),
        ])
