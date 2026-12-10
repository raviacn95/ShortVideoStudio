from __future__ import annotations

import json

import pytest

from studio.assemble.beatsync import best_offset, licence, score, snap_cues


def test_offset_puts_cuts_on_beats() -> None:
    beats = [0.5 * i + 0.13 for i in range(200)]  # 120 bpm, phase 0.13
    cuts = [1.0, 2.5, 4.0]
    offset = best_offset(beats, cuts, 10.0, 100.0)
    assert score(beats, cuts, offset) > 2.9
    assert abs(((cuts[0] + offset - 0.13) / 0.5) - round((cuts[0] + offset - 0.13) / 0.5)) < 0.05


def test_offset_skips_beatless_intro() -> None:
    beats = [13.0 + 0.7 * i for i in range(100)]
    assert best_offset(beats, [1.4], 20.0, 90.0) >= 12.9


def test_hits_snap_to_near_beats_only() -> None:
    beats = [0.0, 0.5, 1.0, 1.5, 2.0]
    cues = [("boom", 0.95, 1.0), ("riser", 0.4, 1.0), ("comic", 1.3, 0.5)]
    out = snap_cues(cues, beats, 0.0)
    assert out[0] == ("boom", 1.0, 1.0)
    assert out[1] == ("riser", 0.4, 1.0)  # risers build, they are not snapped
    assert out[2] == ("comic", 1.3, 0.5)  # 0.2 s from a beat: too far to move


def test_bgm_needs_a_commercial_licence(tmp_path) -> None:
    track = tmp_path / "t.mp3"
    track.write_bytes(b"x")
    with pytest.raises(ValueError):
        licence(track)
    (tmp_path / "t.license.json").write_text(json.dumps({"commercial_use": True, "source": "Mixkit"}))
    assert licence(track)["source"] == "Mixkit"
