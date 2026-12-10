"""Original Indian-style background bed: tanpura drone plus a bansuri-like flute in raga Bhoopali.

Generated in code (numpy/scipy), so there is nothing to license or credit. It is a synthesised flute,
not a recording: breath noise, glides (meend) and a late vibrato carry the character. Deterministic
for a given seed, so a re-render gives the same music.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

from studio.assemble.bed import _license, _write_wav

SR = 48000
SA = 146.83                      # D3: tanpura Sa; the flute sings from the octave above
BHOOPALI = (0, 2, 4, 7, 9)       # Sa Re Ga Pa Dha, in semitones
LADDER = [12 * octave + step for octave in (0, 1, 2) for step in BHOOPALI] + [36]   # 16 steps, Sa to Sa''
TANPURA = (-5, 0, 0, -12)        # Pa(low) Sa Sa Sa(low), semitones from SA
ENTRY_S = 3.0                    # the drone sounds alone first
TAIL_S = 2.5


def _hz(semitones: float) -> float:
    return SA * 2 ** (semitones / 12)


def _melody(seconds: float, rng: np.random.Generator) -> list[tuple[float, float, int]]:
    """(start, length, ladder index): slow phrases that rise, turn and return to Sa, with rests between."""
    notes: list[tuple[float, float, int]] = []
    t, pos = ENTRY_S, 5            # start on the middle Sa
    while t < seconds - TAIL_S - 1.0:
        for _ in range(int(rng.integers(3, 6))):
            length = float(rng.choice([0.9, 1.3, 1.8, 2.4]))
            if t + length > seconds - TAIL_S:
                break
            notes.append((t, length, pos))
            t += length * 0.92
            pos = int(np.clip(pos + rng.choice([-2, -1, -1, 1, 1, 2]), 3, 12))
        notes.append((t, 1.6, 5))  # phrase ends on Sa
        t += 1.6 + float(rng.uniform(0.8, 1.8))
        pos = int(rng.integers(5, 9))
    return notes


def _flute(seconds: float, rng: np.random.Generator) -> np.ndarray:
    out = np.zeros(int(seconds * SR))
    breath_filter = butter(2, [1800, 6500], btype="band", fs=SR, output="sos")
    previous = _hz(LADDER[5])
    for start, length, index in _melody(seconds, rng):
        count = int((length + 0.3) * SR)
        t = np.arange(count) / SR
        target = _hz(LADDER[index])
        glide = np.clip(t / 0.14, 0, 1)                     # meend from the previous note
        freq = previous + (target - previous) * (3 * glide**2 - 2 * glide**3)
        freq = freq * (1 + 0.006 * np.clip((t - 0.35) / 0.4, 0, 1) * np.sin(2 * np.pi * 5.3 * t))   # vibrato arrives late
        phase = 2 * np.pi * np.cumsum(freq) / SR
        tone = np.sin(phase) + 0.30 * np.sin(2 * phase) + 0.10 * np.sin(3 * phase) + 0.04 * np.sin(4 * phase)
        env = np.minimum(t / 0.09, 1) * np.where(t < length, 1.0, np.exp(-(t - length) / 0.09))
        env = env * (0.85 + 0.15 * np.sin(np.pi * np.clip(t / length, 0, 1)))   # gentle swell
        breath = sosfilt(breath_filter, rng.standard_normal(count)) * 0.05
        begin = int(start * SR)
        end = min(begin + count, len(out))
        out[begin:end] += ((tone * 0.55 + breath) * env)[: end - begin]
        previous = target
    return out


def _tanpura(seconds: float) -> np.ndarray:
    out = np.zeros(int(seconds * SR) + 4 * SR)
    step, cycle = 0.95, 4.4
    t = np.arange(int(5.5 * SR)) / SR
    harmonics = np.arange(1, 15)
    for k in range(int(seconds / cycle) + 2):
        for n, semis in enumerate(TANPURA):
            begin = int((k * cycle + n * step) * SR)
            if begin >= len(out):
                break
            f0 = _hz(semis)
            decay = np.exp(-t / 3.2)
            bloom = (1 - np.exp(-t / 0.4)) * np.exp(-t / 2.0)   # the buzzing upper partials (jivari) swell after the pluck
            pluck = sum(np.sin(2 * np.pi * f0 * h * t) * (h ** -0.9) * (decay if h < 5 else 0.6 * bloom) for h in harmonics)
            end = min(begin + len(t), len(out))
            out[begin:end] += pluck[: end - begin] * 0.22
    return out[: int(seconds * SR)]


def _reverb(signal: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    t = np.arange(int(1.8 * SR)) / SR
    impulse = np.stack([rng.standard_normal(len(t)) * np.exp(-t / 0.55) for _ in range(2)], axis=1)
    impulse /= np.abs(impulse).sum(axis=0, keepdims=True) + 1e-9
    wet = np.stack([fftconvolve(signal, impulse[:, ch])[: len(signal)] for ch in range(2)], axis=1)
    return wet * 2.2


def render(seconds: float, seed: int = 108) -> np.ndarray:
    """Stereo float array (n, 2) for `seconds` of music."""
    seconds = max(float(seconds), ENTRY_S + TAIL_S)
    rng = np.random.default_rng(seed)
    drone, flute = _tanpura(seconds), _flute(seconds, rng)
    dry = np.stack([drone * 0.85 + flute * 0.55, drone * 0.85 + flute * 0.65], axis=1)
    mix = dry * 0.72 + _reverb(drone * 0.4 + flute * 0.9, rng) * 0.28
    n = len(mix)
    fade_in, fade_out = np.minimum(np.arange(n) / (1.5 * SR), 1), np.minimum((n - np.arange(n)) / (TAIL_S * SR), 1)
    mix = mix * (fade_in * fade_out)[:, None]
    return mix / (np.abs(mix).max() + 1e-9) * 0.7


def write_bansuri_bed(dest: Path, seconds: float, seed: int = 108) -> dict[str, Any]:
    _write_wav(dest, render(seconds, seed))
    licence = _license(dest, "devotional", "music")
    licence.update({"source": "generated in-repo (studio/assemble/bansuri.py)", "style": "tanpura drone + synthesised bansuri, raga Bhoopali"})
    dest.with_suffix(".license.json").write_text(json.dumps(licence, indent=2), encoding="utf-8")
    return licence
