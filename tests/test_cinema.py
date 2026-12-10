from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from studio.visuals.cinema import MIN_SHOT_S, apply_look, camera, shot_times


def test_shot_times_cut_and_too_short_cuts() -> None:
    assert shot_times(3.0, 1.4, 2) == [(0.0, 1.4), (1.4, 1.6)]
    assert shot_times(3.0, None, 2) == [(0.0, 3.0)]
    assert shot_times(3.0, MIN_SHOT_S / 2, 2) == [(0.0, 3.0)]
    assert shot_times(3.0, 1.4, 1) == [(0.0, 3.0)]


def test_shake_settles_and_pulse_zooms() -> None:
    _s, dx0, _dy0 = camera(0.05, 3.0, "shake", 0.06, 1080, 1)
    _s, dx1, _dy1 = camera(2.5, 3.0, "shake", 0.06, 1080, 1)
    assert abs(dx1) < abs(dx0) or abs(dx0) < 1
    base, _, _ = camera(0.15, 3.0, "drift", 0.06, 1080, 1)
    pulsed, _, _ = camera(0.15, 3.0, "pulse", 0.06, 1080, 1)
    assert pulsed > base


def test_looks_tint_but_natural_is_unchanged() -> None:
    import numpy as np

    grey = np.full((4, 4, 3), 128, dtype=np.uint8)
    assert (apply_look(grey, "natural") == grey).all()
    red = apply_look(grey, "crisis")
    assert red[0, 0, 2] > red[0, 0, 0]  # BGR: red up, blue down


def test_cut_point_is_a_word_start_near_mid_line(tmp_path: Path) -> None:
    from adapters.freestock import cut_point

    audio = tmp_path / "audio"
    audio.mkdir()
    words = [{"word": w, "start": s, "end": s + 0.4} for w, s in (("a", 0.0), ("b", 0.5), ("c", 1.0), ("d", 1.5), ("e", 2.0), ("x", 3.0), ("y", 3.5), ("z", 4.0))]
    (audio / "voice_words.json").write_text(json.dumps({"words": words}), encoding="utf-8")
    beats = [{"line": "a b c d e"}, {"line": "x y z"}]
    job = SimpleNamespace(dir=tmp_path)
    assert cut_point(job, beats, 0) == 1.0  # middle of 0.0..2.4 -> word "c"
    assert cut_point(job, beats, 1) == 0.5  # only "y" sits between the first and last words


def test_writer_two_shot_prompts_and_callouts() -> None:
    from studio.story.ollama_lines import _ai_images, _callouts

    images = _ai_images({"0": ["shot one", "shot two"], "1": "single", "9": ["x", "y"]}, 5)
    assert images == {0: ["shot one", "shot two"], 1: "single"}
    assert _callouts({"0": "  गाँव का   डॉन ", "7": "out of range"}, 5) == {0: "गाँव का डॉन"}
