"""Pick up Google Flow clips the user made and turn them into frame sets a reel page can draw.

    clips = find_flow_clips(Path("runs/glider_reel/flow"))        # {3: Path(".../flow_s3_runway.mp4")}
    n = extract_frames(clips[3], Path("web/clip/f3"), seconds=5.0)   # 150 jpgs at 30 fps

Naming matches the shot list (flow_shotlist.txt): `flow_s<beat number>_<anything>.mp4`, beat numbers start at 1.
Only the user can sign in and generate in Flow; this just makes dropping the mp4s in a folder enough. A Flow clip
must be shown as an artistic reconstruction (the page adds that label). Idea adapted from stickman-video-director's
"model engine vs code engine" choice: use a generated clip where there is one, a code-drawn scene where there is not.
"""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

NAME = re.compile(r"^flow_s(\d+)_.+\.mp4$", re.IGNORECASE)


def find_flow_clips(folder: Path) -> dict[int, Path]:
    """Beat number -> clip. If two files claim one beat the newest wins; a missing folder means no clips."""
    folder = Path(folder)
    if not folder.is_dir():
        return {}
    found: dict[int, Path] = {}
    for path in sorted(folder.iterdir(), key=lambda p: p.stat().st_mtime):
        match = NAME.match(path.name)
        if match and path.is_file():
            found[int(match.group(1))] = path
    return found


def extract_frames(clip: Path, out_dir: Path, seconds: float, fps: int = 30, width: int = 960) -> int:
    """Write 001.jpg ... for the first `seconds` of the clip, scaled to `width`; returns the frame count."""
    if seconds <= 0:
        raise ValueError("seconds must be positive")
    out_dir = Path(out_dir)
    shutil.rmtree(out_dir, ignore_errors=True)            # only ever the frame folder this tool was told to write
    out_dir.mkdir(parents=True)
    done = subprocess.run(["ffmpeg", "-y", "-v", "error", "-t", f"{seconds:.3f}", "-i", str(clip), "-r", str(fps),
                           "-vf", f"scale={width}:-2", "-q:v", "4", str(out_dir / "%03d.jpg")],
                          capture_output=True, text=True)
    count = len(list(out_dir.glob("*.jpg")))
    if done.returncode != 0 or count == 0:
        raise RuntimeError(f"could not read {clip.name}: {done.stderr.strip()[:200] or 'no frames'}")
    return count
