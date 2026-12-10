"""Estimate when each word of a spoken line is said, for word-by-word highlighted subtitles.

    words = word_times("तारीख़ थी तेईस जुलाई।", audio_float_array, 24000, at=4.5)
    -> [{"w": "तारीख़", "t0": 4.62, "t1": 4.95}, ...]   (seconds on the reel's clock)

The voice engine gives one audio clip per line, not word marks, so the words share the clip's real speech span
(leading and trailing silence found from the audio) in proportion to their length, with a short pause after
punctuation. It is an estimate: good to a fraction of a second, which is what a highlight needs. Idea from
MoneyPrinterTurbo's word-level subtitles, without its speech-alignment dependency.
"""
from __future__ import annotations

import re

import numpy as np

PAUSE_MARKS = "।,;:?!."
PAUSE_SHARE = 0.9   # a pause counts as this fraction of an average word


def speech_span(audio: np.ndarray, rate: int, floor: float = 0.03) -> tuple[float, float]:
    """Start and end (seconds inside the clip) of the audible part."""
    if len(audio) == 0:
        return 0.0, 0.0
    loud = np.flatnonzero(np.abs(audio) > floor * max(1e-9, float(np.max(np.abs(audio)))))
    if len(loud) == 0:
        return 0.0, len(audio) / rate
    return loud[0] / rate, (loud[-1] + 1) / rate


def weight(word: str) -> float:
    letters = re.findall(r"[\wऀ-ॿ]", word)
    return max(1.0, float(len(letters)))


def word_times(say: str, audio: np.ndarray, rate: int, at: float) -> list[dict]:
    words = say.split()
    if not words:
        return []
    start, end = speech_span(audio, rate)
    mean = sum(weight(w) for w in words) / len(words)
    steps = [(weight(w), mean * PAUSE_SHARE if w[-1] in PAUSE_MARKS and i < len(words) - 1 else 0.0)
             for i, w in enumerate(words)]
    total = sum(a + b for a, b in steps)
    span = max(0.0, end - start)
    out, cursor = [], 0.0
    for w, (size, pause) in zip(words, steps):
        t0 = at + start + span * cursor / total
        t1 = at + start + span * (cursor + size) / total
        out.append({"w": w, "t0": round(t0, 3), "t1": round(t1, 3)})
        cursor += size + pause
    return out
