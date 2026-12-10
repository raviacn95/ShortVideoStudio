"""One place every ffmpeg call goes through.

H.264 encodes move to the Intel GPU (h264_qsv) when it is present: about 4x faster than
CPU libx264 on this PC. A call that fails on QSV is re-run unchanged on libx264, so a
driver hiccup never fails a stage. STUDIO_HWENC=0 turns the GPU path off.
STUDIO_FFMPEG_TRACE=<file> appends one JSON line per call (seconds, encoder, output).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from functools import lru_cache
from pathlib import Path

QSV_PRESETS = {"ultrafast": "veryfast", "superfast": "veryfast", "placebo": "veryslow"}
X264_ONLY = {"-tune", "-x264-params", "-x264opts"}


def ffmpeg_bin() -> str:
    found = shutil.which("ffmpeg")
    if not found:
        raise RuntimeError("ffmpeg not on PATH")
    return found


@lru_cache(maxsize=1)
def qsv_ok() -> bool:
    """True when this machine can encode H.264 on the Intel GPU (probed once per process)."""
    if os.environ.get("STUDIO_HWENC", "1") == "0":
        return False
    try:
        subprocess.run(
            [ffmpeg_bin(), "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=black:s=256x256:d=0.2",
             "-c:v", "h264_qsv", "-f", "null", "-"],
            check=True, capture_output=True, timeout=20,
        )
    except (OSError, subprocess.SubprocessError, RuntimeError):
        return False
    return True


def hw_args(args: list[str]) -> list[str]:
    """The same call with libx264 swapped for h264_qsv (crf -> global_quality); unchanged when no GPU."""
    if not _x264_at(args) or not qsv_ok():
        return list(args)
    last_input = max((i for i, a in enumerate(args) if a == "-i"), default=-1)
    out: list[str] = []
    skip = False
    for i, arg in enumerate(args):
        if skip:
            skip = False
            continue
        nxt = args[i + 1] if i + 1 < len(args) else ""
        if arg == "-c:v" and nxt == "libx264":
            out += ["-c:v", "h264_qsv"]
            skip = True
        elif arg == "-crf":
            out += ["-global_quality", nxt]
            skip = True
        elif arg == "-preset":
            out += ["-preset", QSV_PRESETS.get(nxt, nxt)]
            skip = True
        elif arg in X264_ONLY:
            skip = True
        elif arg == "-pix_fmt" and nxt == "yuv420p" and i > last_input:
            out += ["-pix_fmt", "nv12"]
            skip = True
        else:
            out.append(arg)
    return out


def _x264_at(args: list[str]) -> bool:
    return any(a == "-c:v" and b == "libx264" for a, b in zip(args, args[1:]))


def _trace(started: float, args: list[str], codec: str) -> None:
    path = os.environ.get("STUDIO_FFMPEG_TRACE")
    if not path:
        return
    row = {"s": round(time.perf_counter() - started, 2), "codec": codec, "out": Path(args[-1]).name if args else ""}
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")


def run(args: list[str]) -> None:
    started = time.perf_counter()
    base = [ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error"]
    fast = hw_args(args)
    if fast != args:
        try:
            subprocess.run([*base, *fast], check=True, capture_output=True, text=True)
            _trace(started, args, "qsv")
            return
        except subprocess.CalledProcessError:
            started = time.perf_counter()  # GPU refused this one: same call on the CPU
    subprocess.run([*base, *args], check=True, capture_output=True, text=True)
    _trace(started, args, "x264" if _x264_at(args) else "-")
