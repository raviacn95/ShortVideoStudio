import json

import numpy as np
import pytest

from studio.story.ollama_lines import _parse
from studio.visuals.diagram import TYPES, background, diagram_clip, draw, ease, hex_bgr, valid

SPECS = {
    "stat": {"type": "stat", "value": "3", "label": "hearts", "sub": "and blue blood"},
    "compare": {"type": "compare", "left": {"title": "Human", "color": "#d62828", "lines": ["Iron"]}, "right": {"title": "Octopus", "color": "#3a86ff", "lines": ["Copper"]}},
    "flow": {"type": "flow", "loop": True, "nodes": [{"label": "A", "x": 0.2, "y": 0.2}, {"label": "B", "x": 0.8, "y": 0.8}]},
    "pulse": {"type": "pulse", "label": "Main heart", "note": "stops", "flat_at": 0.5},
    "ring": {"type": "ring", "fraction": 0.66, "label": "in the arms"},
}


def test_every_type_has_a_spec_here():
    assert set(SPECS) == set(TYPES)


@pytest.mark.parametrize("kind", TYPES)
def test_each_diagram_draws_only_above_the_captions(kind):
    frame = np.zeros((384, 216, 3), dtype=np.uint8)
    draw(frame, {**SPECS[kind], "title": "Title"}, 2.5, 3.0)
    assert frame.any()
    assert not frame[int(384 * 0.6):].any()  # caption band and below stay untouched


def test_helpers():
    assert ease(0.0, 0.5) == 0 and ease(2.0, 0.5) == 1
    assert hex_bgr("#ff0000", (0, 0, 0)) == (0, 0, 255) and hex_bgr("bad", (1, 2, 3)) == (1, 2, 3)
    assert valid(SPECS["ring"]) and not valid({"type": "pie"}) and not valid("ring")
    assert background(None, 54, 96).shape == (96, 54, 3)


def test_diagram_clip_renders(tmp_path):
    diagram_clip(SPECS["pulse"], None, tmp_path / "d.mp4", 1.0, 108, 192, 10, "draft")
    assert (tmp_path / "d.mp4").stat().st_size > 0


def test_writer_diagrams_keep_only_valid_specs_for_real_lines():
    raw = json.dumps({"hooks": ["a b c", "d e f", "g h i"], "lines": ["one two three"] * 3,
                      "diagrams": {"0": SPECS["stat"], "1": {"type": "pie"}, "7": SPECS["ring"]}})
    assert _parse(raw, 3)["diagrams"] == {0: SPECS["stat"]}


def test_punch_words_follow_real_speech_and_skip_diagrams():
    from studio.assemble.render import _punches

    beats = [{"shot_type": "text-punch", "punch": {"text": "A", "at": 0.2}, "start": 9, "end": 10},
             {"shot_type": "text-punch", "punch": {"text": "B"}, "diagram": {"type": "stat"}},
             {"shot_type": "text-punch", "punch": {"text": "C", "at": 0.1}, "start": 1, "end": 2}]
    found = _punches(beats, [2.0, 3.0, 2.5])
    assert [(p["text"], round(p["start"], 2)) for p in found] == [("A", 0.2), ("C", 5.1)]


def test_line_gaps_come_from_the_voice_stage(tmp_path):
    from studio.voice.wavutil import line_gaps

    assert line_gaps(tmp_path, 2) == [0.1, 0.1]
    (tmp_path / "voice_meta.json").write_text(json.dumps({"gap_s": 0.1, "gaps": [0.28, 0.32]}))
    assert line_gaps(tmp_path, 2) == [0.28, 0.32]
    assert line_gaps(tmp_path, 3) == [0.1, 0.1, 0.1]  # mismatch: fall back to the fixed gap


def test_writer_file_with_wrong_line_count_fails(tmp_path, monkeypatch):
    from studio.story.ollama_lines import _writer_file

    path = tmp_path / "w.json"
    path.write_text(json.dumps({"hooks": ["a b c", "d e f", "g h i"], "lines": ["one two three"] * 4}))
    monkeypatch.setenv("STUDIO_WRITER_FILE", str(path))
    with pytest.raises(ValueError, match="has 4 lines; the story has 3 beats"):
        _writer_file(3)
