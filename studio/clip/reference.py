"""Learn a reference video's rhythm, never its content (idea from hypit-ai/hypit:
"watch the reference, discover why it holds attention").

    python -m studio.clip.reference path/to/viral.mp4 [--no-speech] > pacing.json

Measures shot cuts (ffmpeg scene score), shot lengths, time to first cut, and speech
speed (local Whisper). The script writer uses the profile to match line count and line
length to the reference's cut rhythm. Only for videos the user may watch and study.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import subprocess
import sys
from pathlib import Path
from typing import Any

SCENE_THRESHOLD = 0.3   # ffmpeg scene score that counts as a cut
_MIN_SHOT_S = 0.25      # cuts closer than this are flashes, not shots
_PTS = re.compile(r"pts_time:([0-9.]+)")


def cut_times(video: Path, threshold: float = SCENE_THRESHOLD) -> list[float]:
    """Seconds at which a new shot starts (ffmpeg scene detection on a downscaled stream)."""
    vf = f"scale=160:-2,select='gt(scene,{threshold})',showinfo"
    done = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-vf", vf, "-an", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )
    if done.returncode != 0:
        raise OSError(f"ffmpeg could not read {video}: {done.stderr.strip()[-200:]}")
    cuts: list[float] = []
    for t in (float(m) for m in _PTS.findall(done.stderr)):
        if not cuts or t - cuts[-1] >= _MIN_SHOT_S:
            cuts.append(round(t, 2))
    return cuts


def duration_s(video: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
        capture_output=True, text=True, check=True,
    )
    return float(out.stdout.strip())


def shot_profile(cuts: list[float], duration: float) -> dict[str, Any]:
    bounds = [0.0, *[c for c in cuts if 0 < c < duration], duration]
    shots = [round(b - a, 2) for a, b in zip(bounds, bounds[1:]) if b - a > 0]
    return {
        "duration_s": round(duration, 2),
        "shots": len(shots),
        "shot_s": {
            "mean": round(statistics.mean(shots), 2) if shots else 0.0,
            "median": round(statistics.median(shots), 2) if shots else 0.0,
            "max": max(shots, default=0.0),
        },
        "first_cut_s": bounds[1] if len(bounds) > 2 else round(duration, 2),
        "cuts": [round(c, 2) for c in bounds[1:-1]],
    }


def speech_profile(video: Path) -> dict[str, Any]:
    from studio.qa.checks import _av_open
    from studio.voice.align import _whisper_model

    _av_open()  # PyAV 19 dropped metadata_errors; faster-whisper still passes it
    segments, _info = _whisper_model().transcribe(str(video), word_timestamps=True, vad_filter=True)
    words = [w for seg in segments for w in (seg.words or [])]
    if not words:
        return {"words": 0, "wps": 0.0, "speech_start_s": None}
    spoken = max(0.1, words[-1].end - words[0].start)
    return {"words": len(words), "wps": round(len(words) / spoken, 2), "speech_start_s": round(words[0].start, 2)}


def writer_targets(profile: dict[str, Any]) -> dict[str, Any]:
    """Turn the measured rhythm into script-writer targets: one line per shot, sized to fit it."""
    shot = float(profile["shot_s"]["median"]) or 3.0
    wps = float((profile.get("speech") or {}).get("wps") or 2.8)
    return {
        "lines": max(6, min(16, int(profile["shots"]))),
        "words_per_line": max(4, min(11, round(shot * wps))),
        "hook_max_s": round(min(3.0, float(profile["first_cut_s"])), 2),
    }


def pacing_profile(video: Path, speech: bool = True) -> dict[str, Any]:
    profile = shot_profile(cut_times(video), duration_s(video))
    if speech:
        profile["speech"] = speech_profile(video)
    profile["targets"] = writer_targets(profile)
    return profile


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Measure a reference video's pacing (cuts, speech speed).")
    parser.add_argument("video", type=Path)
    parser.add_argument("--no-speech", action="store_true", help="skip Whisper (cuts only, ~2 s)")
    args = parser.parse_args(argv)
    if not args.video.is_file():
        parser.error(f"no such file: {args.video}")
    json.dump(pacing_profile(args.video, speech=not args.no_speech), sys.stdout, indent=1)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
