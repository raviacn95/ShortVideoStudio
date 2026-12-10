"""Beat-synced background music (librosa), following video-shotcraft's music-beat-sync method.

librosa finds the track's beat grid once (cached next to the track). For a reel we then pick the
start offset into the track that puts the most scene cuts on a beat, cut the BGM there, and snap
the drama hits (boom / whoosh / comic) onto the nearest beat when one is close enough.
"""
from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path
from typing import Any

from studio.ffmpeg import ffmpeg_bin

BEAT_TOLERANCE_S = 0.06   # a cut within this of a beat counts as on the beat (Gaussian width)
OFFSET_STEP_S = 0.02      # search resolution for the start offset
SNAP_MAX_S = 0.12         # move a hit onto a beat only when it is this close
SNAP_KINDS = frozenset({"boom", "whoosh", "comic", "hook"})
FADE_OUT_S = 1.2
BED_LUFS = -34    # the mux ducks with a fixed makeup gain (~+18 dB) made for quiet beds: bring a mastered track down first


def analyze(track: Path) -> dict[str, Any]:
    """{"tempo": bpm, "beats": [s], "duration": s}; cached as <track>.beats.json."""
    cache = track.with_suffix(".beats.json")
    if cache.is_file() and cache.stat().st_mtime >= track.stat().st_mtime:
        return json.loads(cache.read_text(encoding="utf-8"))
    import librosa
    import numpy as np

    y, sr = librosa.load(str(track), sr=22050, mono=True)
    tempo, frames = librosa.beat.beat_track(y=y, sr=sr)
    beats = librosa.frames_to_time(frames, sr=sr)
    data = {"tempo": round(float(np.atleast_1d(tempo)[0]), 2), "beats": [round(float(b), 4) for b in beats], "duration": round(len(y) / sr, 3)}
    cache.write_text(json.dumps(data), encoding="utf-8")
    return data


def _nearest(beats: list[float], t: float) -> float:
    import bisect

    i = bisect.bisect_left(beats, t)
    near = [beats[j] for j in (i - 1, i) if 0 <= j < len(beats)]
    return min(near, key=lambda b: abs(b - t)) if near else t


def score(beats: list[float], cuts: list[float], offset: float) -> float:
    """How well cuts land on beats if the track starts at `offset` (1.0 per perfect cut)."""
    total = 0.0
    for cut in cuts:
        d = _nearest(beats, cut + offset) - (cut + offset)
        total += math.exp(-((d / BEAT_TOLERANCE_S) ** 2))
    return total


def best_offset(beats: list[float], cuts: list[float], length: float, track_s: float) -> float:
    """Start offset into the track (0 .. track_s - length) that puts most cuts on beats."""
    first = max(0.0, beats[0] - 0.1) if beats else 0.0  # skip a beatless intro
    span = max(0.0, track_s - length - first)
    if not beats or not cuts or span <= 0:
        return round(first, 3)
    steps = int(span / OFFSET_STEP_S) + 1
    best, best_score = first, -1.0
    for k in range(steps):
        offset = first + k * OFFSET_STEP_S
        s = score(beats, cuts, offset)
        if s > best_score + 1e-9:
            best, best_score = offset, s
    return round(best, 3)


def snap_cues(cues: list[tuple[str, float, float]], beats: list[float], offset: float) -> list[tuple[str, float, float]]:
    """Hits move onto the nearest beat (in reel time) when one is within SNAP_MAX_S."""
    out = []
    for kind, start, length in cues:
        if kind in SNAP_KINDS:
            beat = _nearest(beats, start + offset) - offset
            if abs(beat - start) <= SNAP_MAX_S and beat >= 0:
                start = round(beat, 3)
        out.append((kind, start, length))
    return out


def write_bgm(track: Path, dest: Path, offset: float, seconds: float) -> None:
    """Cut the track from `offset` for `seconds`, with a short fade-out at the end."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    fade_at = max(0.0, seconds - FADE_OUT_S)
    subprocess.run(
        [ffmpeg_bin(), "-v", "error", "-y", "-ss", f"{offset:.3f}", "-t", f"{seconds:.3f}", "-i", str(track),
         "-af", f"loudnorm=I={BED_LUFS}:TP=-9:LRA=11,afade=t=out:st={fade_at:.3f}:d={FADE_OUT_S},aresample=48000", "-ac", "2", str(dest)],
        check=True, capture_output=True,
    )


def licence(track: Path) -> dict[str, Any]:
    """The track's licence record; refuses a track without one that allows commercial use."""
    meta = track.with_suffix(".license.json")
    if not meta.is_file():
        raise ValueError(f"no licence record for {track.name}")
    data = json.loads(meta.read_text(encoding="utf-8"))
    if not data.get("commercial_use"):
        raise ValueError(f"{track.name}: licence does not allow commercial use")
    return data
