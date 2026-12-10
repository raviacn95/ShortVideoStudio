"""Quiet procedural foley for the style beats: clicks, thuds, swishes, ticks. Offline (numpy), peak about -20 dBFS."""
from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

SR = 44100


def _env(n: int, decay: float) -> np.ndarray:
    return np.exp(-np.arange(n) / (SR * decay))


def click(seed: int = 1, length: float = 0.012, gain: float = 0.6) -> np.ndarray:
    n = int(SR * length)
    return np.random.default_rng(seed).uniform(-1, 1, n) * _env(n, length / 3) * gain


def tick(seed: int = 1) -> np.ndarray:
    return click(seed, 0.006, 0.35)


def thud(gain: float = 0.9) -> np.ndarray:
    n = int(SR * 0.35)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * (60 - 25 * t) * t) * _env(n, 0.09) * gain
    snap = click(3, 0.03, 0.35)
    body[: len(snap)] += snap
    return body


def swish(gain: float = 0.35) -> np.ndarray:
    n = int(SR * 0.3)
    noise = np.random.default_rng(7).uniform(-1, 1, n)
    k = np.ones(40) / 40
    soft = np.convolve(noise, k, mode="same")
    return soft * np.sin(np.linspace(0, np.pi, n)) ** 2 * gain * 2


def flutter() -> np.ndarray:
    n = int(SR * 0.5)
    t = np.arange(n) / SR
    return np.random.default_rng(9).uniform(-1, 1, n) * (np.sin(2 * np.pi * 38 * t) > 0) * np.sin(np.pi * t / 0.5) * 0.3


def cues_for(beat: dict) -> list[tuple[float, str]]:
    """(seconds from the beat start, sound name) for one beat."""
    style, d, dur = beat["style"], beat.get("data", {}), beat["dur"]
    if style == "swiss_grid":
        return [(0.05, "click")]
    if style == "callout_kit":
        return [(o["at"], "swish") for o in d.get("spots", [])]
    if style == "quote_cinema":
        return [(min(dur - 0.4, 0.3 + 0.28 * len(str(d.get("quote", "")).split())), "thud")]
    if style == "vhs":
        return [(t, "flutter") for t in np.arange(4.0, dur, 5.0)]
    if style == "evidence_board":
        nodes = d.get("nodes", [])
        out = [(n.get("at", 0.3 + i * ((dur - 1.6) / max(1, len(nodes)))), "tick") for i, n in enumerate(nodes)]
        return out + ([(dur - 1.2, "thud")] if d.get("stamp") else [])
    if style == "terminal":
        return [(ln["t"] + k * 0.05, "tick") for ln in d.get("lines", []) for k in range(0, min(10, len(ln["text"])), 2)]
    if style == "breaking_desk":
        return [(0.5 + k * 0.06, "tick") for k in range(0, min(24, len(d.get("headline", ""))))]
    if style == "timeline_rail":
        return [(0.3 + i * (dur - 1) / max(1, len(d.get("nodes", []))), "tick") for i in range(len(d.get("nodes", [])))]
    if style == "isotype":
        return [(1.6 + k * 0.08, "tick") for k in range(int(d.get("highlight", 0)))]
    if style == "doc_cinema":
        return [(0.05 + k * 0.035, "tick") for k in range(0, min(18, len(d.get("stamp", ""))), 1)]
    return [(0.05, "thud")]


def render_foley(spec: dict, out: Path) -> Path:
    total = max(b["start"] + b["dur"] for b in spec["beats"])
    mix = np.zeros(int(SR * (total + 1)))
    lib = {"click": click(), "tick": tick(), "thud": thud(), "swish": swish(), "flutter": flutter()}
    for beat in spec["beats"]:
        for t, name in cues_for(beat):
            a = int((beat["start"] + t) * SR)
            snd = lib[name]
            mix[a:a + len(snd)] += snd[: max(0, len(mix) - a)]
    peak = np.max(np.abs(mix)) or 1.0
    mix = mix / peak * 0.1                                  # about -20 dBFS peak
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype("<i2").tobytes())
    return out
