import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from word_timing import speech_span, word_times  # noqa: E402

RATE = 1000


def clip(lead=0.5, speech=2.0, tail=0.5):
    return np.concatenate([np.zeros(int(lead * RATE)), 0.5 * np.ones(int(speech * RATE)), np.zeros(int(tail * RATE))])


def test_speech_span_finds_silence_edges():
    start, end = speech_span(clip(), RATE)
    assert abs(start - 0.5) < 0.01 and abs(end - 2.5) < 0.01


def test_words_cover_speech_span_in_order_without_overlap():
    words = word_times("एक दो तीन चार", clip(), RATE, at=10.0)
    assert [w["w"] for w in words] == ["एक", "दो", "तीन", "चार"]
    assert words[0]["t0"] >= 10.5 - 0.01 and words[-1]["t1"] <= 12.5 + 0.01
    assert all(a["t1"] <= b["t0"] + 1e-9 for a, b in zip(words, words[1:]))
    assert all(w["t1"] > w["t0"] for w in words)


def test_longer_word_gets_more_time_and_punctuation_adds_a_gap():
    words = word_times("hi extraordinarily।", clip(), RATE, at=0.0)
    assert (words[1]["t1"] - words[1]["t0"]) > (words[0]["t1"] - words[0]["t0"])
    gapped = word_times("hi, there", clip(), RATE, at=0.0)
    plain = word_times("hi there", clip(), RATE, at=0.0)
    assert (gapped[1]["t0"] - gapped[0]["t1"]) > (plain[1]["t0"] - plain[0]["t1"])


def test_empty_inputs_are_safe():
    assert word_times("", clip(), RATE, 0.0) == []
    assert speech_span(np.zeros(0), RATE) == (0.0, 0.0)
    assert word_times("a b", np.zeros(500), RATE, 1.0)[0]["t0"] >= 1.0
