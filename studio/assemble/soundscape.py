"""Topic-matched sound design: a setting bed plus sounds that follow the words.

Replaces the generic music bed and wind/birds air for series listed in the assemble
option ``soundscape_series``. Everything is synthesized here (license: original), so a
video about the ocean sounds like water, and the line about a heart gets a heartbeat.
"""
from __future__ import annotations

import re
import wave
from pathlib import Path
from typing import Any

SR = 48000

# Setting beds: the first kind with the most keyword hits over the whole script wins.
BEDS: dict[str, tuple[str, ...]] = {
    "underwater": ("ocean", "sea", "octopus", "fish", "water", "reef", "gills", "swim", "swims", "deep", "whale", "shark", "coral"),
    "cabin": ("airplane", "plane", "flight", "cabin", "jet", "pilot", "altitude"),
    "space": ("space", "planet", "star", "orbit", "rocket", "moon", "galaxy", "astronaut"),
    "city": ("city", "traffic", "car", "street", "road", "train"),
    "forest": ("forest", "tree", "trees", "bird", "birds", "jungle", "leaf"),
    "drama": ("don", "boss", "gangster", "mafia", "showdown"),  # desi drama score: drone + drum pulse
}
# One-shot sounds on the line that mentions them.
CUES: dict[str, tuple[str, ...]] = {
    # Drama stings, matched on Hindi (Devanagari) and English words; the first kind that matches wins.
    "comic": ("खा", "माला", "boing", "oops"),
    "boom": ("डॉन", "खतरनाक", "हिम्मत", "चश्मा", "बॉस", "don", "boss", "dare"),
    "whoosh": ("आया", "भागा", "गाड़ी", "ran", "arrived"),
    "riser": ("चुप", "साँसें", "सन्नाटा", "silent", "silence"),
    "sparkle": ("इसीलिए", "sparkle"),  # closes shotcraft's riser -> impact -> sparkle phrase on the ending line
    "heartbeat": ("heart", "hearts", "heartbeat", "pulse", "pumps", "beating"),
    "bubbles": ("swim", "swims", "swimming", "bubble", "bubbles", "breathe", "gills"),
    "shimmer": ("brain", "neurons", "nerves", "nerve", "signal", "think", "remember"),
    "tick": ("copper", "metal", "iron", "clock", "seconds"),
    "laugh": ("tickle", "laugh", "laughing", "giggle"),
}


def _words(text: str) -> list[str]:
    return re.findall(r"[a-zऀ-ॿ]+", text.lower())


def pick_bed(texts: list[str]) -> str | None:
    words = [w for text in texts for w in _words(text)]
    scores = {kind: sum(words.count(k) for k in keys) for kind, keys in BEDS.items()}
    best = max(scores, key=lambda kind: scores[kind])
    return best if scores[best] > 0 else None


HITS = frozenset({"boom", "whoosh", "comic"})  # one-shot hits: start in the silence before the line


def plan_cues(lines: list[str], durations: list[float], leads: list[float] | None = None, forced: list[str | None] | None = None) -> list[tuple[str, float, float]]:
    """(cue, start_s, length_s): at most one cue per line, the first matching kind.

    ``leads`` is the silence before each line; a hit starts inside it so it is heard on its own.
    """
    cues: list[tuple[str, float, float]] = []
    start = 0.0
    leads = leads or [0.0] * len(lines)
    forced = forced or [None] * len(lines)
    for line, dur, lead, pick in zip(lines, durations, leads, forced, strict=True):
        words = set(_words(line))
        kind = pick if pick in CUES else next((k for k, keys in CUES.items() if words & set(keys)), None)  # writer's sfx wins
        if kind:
            early = min(lead, 0.5) if kind in HITS else 0.0
            cues.append((kind, max(0.0, start - early), dur + early))
        start += dur
    return cues


def _bed(kind: str, n: int, rng: Any) -> Any:
    import numpy as np

    t = np.arange(n) / SR
    noise = rng.normal(0, 1, n).astype(np.float32)
    if kind == "underwater":
        low = _lowpass(noise, 0.004) * 6
        swell = 0.6 + 0.4 * np.sin(2 * np.pi * 0.11 * t)
        bed = low * swell + _bubble_train(n, rng, rate=1.4, gain=0.18)
    elif kind == "cabin":
        bed = _lowpass(noise, 0.02) * 2.5 + 0.08 * np.sin(2 * np.pi * 110 * t)
    elif kind == "space":
        bed = 0.12 * np.sin(2 * np.pi * 55 * t) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.07 * t)) + _lowpass(noise, 0.002) * 3
    elif kind == "city":
        bed = _lowpass(noise, 0.03) * 2 * (0.8 + 0.2 * np.sin(2 * np.pi * 0.2 * t))
    elif kind == "drama":
        bed = _drama_bed(t, noise, rng)
    elif kind == "hits":  # a licensed BGM carries the music; the soundscape only adds the hits
        bed = _lowpass(noise, 0.002) * 0.3
    else:  # forest
        bed = _lowpass(noise, 0.05) * 1.2
    return bed.astype(np.float32)


def _drama_bed(t: Any, noise: Any, rng: Any) -> Any:
    """Low drone (root + fifth) under a drum pulse that builds over the reel."""
    import numpy as np

    total = max(float(t[-1]), 1e-3) if len(t) else 1.0
    build = 0.45 + 0.55 * t / total
    drone = 0.16 * (np.sin(2 * np.pi * 55 * t) + 0.6 * np.sin(2 * np.pi * 82.4 * t)) * (0.8 + 0.2 * np.sin(2 * np.pi * 0.25 * t))
    drums = np.zeros_like(drone)
    for i, beat in enumerate(np.arange(0.0, total, 0.6)):
        amp = 1.0 if i % 4 == 0 else 0.55
        i0 = int(beat * SR)
        local = t[: min(len(t) - i0, int(0.35 * SR))]
        drums[i0:i0 + len(local)] += amp * np.sin(2 * np.pi * (70 - 25 * local) * local) * np.exp(-local * 11)
    return (drone + 0.9 * drums) * build + _lowpass(noise, 0.01) * 0.6


def _lowpass(signal: Any, alpha: float) -> Any:
    """One-pole low-pass, vectorised with scipy when present."""
    import numpy as np

    try:
        from scipy.signal import lfilter

        return lfilter([alpha], [1, alpha - 1], signal).astype(np.float32)
    except ImportError:
        out = np.empty_like(signal)
        acc = 0.0
        for i, sample in enumerate(signal):
            acc += alpha * (float(sample) - acc)
            out[i] = acc
        return out


def _bubble(length_s: float, freq: float) -> Any:
    import numpy as np

    t = np.arange(int(length_s * SR)) / SR
    sweep = freq * (1 + 2.5 * t / max(length_s, 1e-3))  # bubbles rise in pitch as they pop
    return np.sin(2 * np.pi * sweep * t) * np.exp(-t * 28)


def _bubble_train(n: int, rng: Any, rate: float, gain: float) -> Any:
    import numpy as np

    out = np.zeros(n, dtype=np.float32)
    pos = int(rng.uniform(0.1, 0.6) * SR)
    while pos < n:
        pop = _bubble(rng.uniform(0.04, 0.09), rng.uniform(300, 900)) * gain * rng.uniform(0.4, 1)
        end = min(n, pos + len(pop))
        out[pos:end] += pop[: end - pos]
        pos += int(rng.exponential(1 / rate) * SR) + int(0.05 * SR)
    return out


def _cue(kind: str, length_s: float, rng: Any) -> Any:
    import numpy as np

    n = int(length_s * SR)
    t = np.arange(n) / SR
    out = np.zeros(n, dtype=np.float32)
    if kind == "heartbeat":  # lub-dub every 0.85 s
        for beat in np.arange(0.05, length_s - 0.3, 0.85):
            for offset, amp in ((0.0, 1.0), (0.22, 0.7)):
                i0 = int((beat + offset) * SR)
                local = t[: min(n - i0, int(0.18 * SR))]
                out[i0:i0 + len(local)] += amp * np.sin(2 * np.pi * 52 * local) * np.exp(-local * 22)
    elif kind == "bubbles":
        out += _bubble_train(n, rng, rate=9, gain=0.5)
    elif kind == "shimmer":
        out += 0.25 * np.sin(2 * np.pi * (880 + 440 * t / length_s) * t) * np.exp(-t * 1.6)
    elif kind == "tick":
        local = t[: int(0.6 * SR)]
        out[: len(local)] += 0.5 * np.sin(2 * np.pi * 2400 * local) * np.exp(-local * 9)
    elif kind == "boom":  # deep impact with a short noise crack
        local = t[: int(min(length_s, 1.6) * SR)]
        out[: len(local)] += 1.1 * np.sin(2 * np.pi * (40 + 50 * np.exp(-local * 6)) * local) * np.exp(-local * 2.6)
        crack = rng.normal(0, 1, int(0.08 * SR)).astype(np.float32) * np.exp(-np.arange(int(0.08 * SR)) / SR * 40)
        out[: len(crack)] += 0.35 * crack[: len(out)]
    elif kind == "whoosh":  # filtered noise swelling past the listener
        local = t[: int(min(length_s, 0.9) * SR)]
        env = np.sin(np.pi * local / max(local[-1], 1e-3)) ** 2 if len(local) else local
        out[: len(local)] += 0.9 * _lowpass(rng.normal(0, 1, len(local)).astype(np.float32), 0.08) * env * 3
    elif kind == "riser":  # tension: pitch and noise climb to the end of the line
        env = (t / max(length_s, 1e-3)) ** 2
        out += env * (0.35 * np.sin(2 * np.pi * (180 + 520 * t / length_s) * t) + 0.5 * _lowpass(rng.normal(0, 1, n).astype(np.float32), 0.05) * 3)
    elif kind == "comic":  # two springy boings
        for k, start in enumerate((0.15, 0.5)):
            i0 = int(start * SR)
            local = t[: min(n - i0, int(0.3 * SR))]
            out[i0:i0 + len(local)] += 0.45 * np.sin(2 * np.pi * (300 + 140 * k) * (1 + 0.25 * np.sin(2 * np.pi * 18 * local)) * local) * np.exp(-local * 9)
    elif kind == "sparkle":  # synth fallback when no recorded sparkle: bright falling chime
        out += 0.3 * np.sin(2 * np.pi * (2600 - 900 * t / max(length_s, 1e-3)) * t) * np.exp(-t * 4)
    elif kind == "laugh":
        for k in range(min(5, int(length_s / 0.16))):
            i0 = int((0.1 + k * 0.16) * SR)
            local = t[: int(0.1 * SR)]
            out[i0:i0 + len(local)] += 0.3 * np.sin(2 * np.pi * 520 * local) * np.exp(-local * 30)
    return out


def _sample(folder: Path | None, kind: str) -> Any:
    """A licensed recorded sound for this cue kind (``<kind>.mp3`` + ``<kind>.license.json``), or None."""
    import json
    import subprocess

    import numpy as np

    if folder is None or not (folder / f"{kind}.mp3").is_file() or not (folder / f"{kind}.license.json").is_file():
        return None
    lic = json.loads((folder / f"{kind}.license.json").read_text(encoding="utf-8"))
    if lic.get("commercial_use") is not True:
        return None
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(folder / f"{kind}.mp3"), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=False).stdout
    audio = np.frombuffer(raw, dtype=np.float32)
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    return (audio / peak * 0.9, lic) if peak > 0 else None


def write_soundscape(dest: Path, seconds: float, bed: str | None, cues: list[tuple[str, float, float]], samples: Path | None = None) -> dict[str, Any]:
    import numpy as np

    rng = np.random.default_rng(7)
    n = int(max(seconds, 0.4) * SR)
    mix = _bed(bed, n, rng) * 0.35 if bed else np.zeros(n, dtype=np.float32)
    if samples is not None and (samples / "hook.mp3").is_file():  # trailer hit on frame one, instead of a boom at 0
        cues = [("hook", 0.0, 2.0), *[c for c in cues if not (c[0] == "boom" and c[1] < 0.5)]]
    used: dict[str, Any] = {}
    for kind, start, length in cues:
        recorded = _sample(samples, kind)
        if recorded is not None:
            sound, used[kind] = recorded[0][: int(max(length, 0.4) * SR * 1.5)], recorded[1]
        else:
            sound = _cue(kind, max(length, 0.4), rng)
        i0 = int(start * SR)
        end = min(n, i0 + len(sound))
        if end > i0:
            mix[i0:end] += sound[: end - i0] * 0.6
    peak = float(np.max(np.abs(mix))) or 1.0
    pcm = (np.clip(mix / peak * 0.5, -1, 1) * 32767).astype("<i2")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(dest), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SR)
        handle.writeframes(pcm.tobytes())
    return {"source": "procedural: studio/assemble/soundscape.py", "license": "original", "commercial_use": True,
            "bed": bed, "cues": [c[0] for c in cues], "kind": "soundscape",
            "samples": [{"cue": k, **v} for k, v in used.items()]}  # recorded SFX mixed in, with their licences
