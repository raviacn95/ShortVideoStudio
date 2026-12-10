from __future__ import annotations

from pathlib import Path

from studio.visuals.fx3d import overlay_args, plan


def test_plan_places_effects_on_their_scenes() -> None:
    spec = {1: {"effect": "title", "text": "बकरा भाई"}, "7": "petals", 3: "unknown", 40: "title"}
    starts, spoken = [0.0, 3.0, 6.0, 9.0, 12.0, 15.0, 18.0, 21.0, 24.0], [3.0] * 9
    out = plan(spec, starts, spoken)
    assert [(s, e) for s, e, *_ in out] == [(1, "title"), (7, "petals")]
    assert out[0][2] == "बकरा भाई" and out[0][3] == 3.0 and out[0][4] == 6.0  # runs into the next scene


def test_overlays_chain_from_their_start_times() -> None:
    inputs, steps = overlay_args([(Path("a"), 1.5), (Path("b"), 9.0)], 30)
    assert inputs.count("-i") == 2
    assert "setpts=PTS+1.500/TB" in steps[0] and "[0:v][fx1]overlay" in steps[1]
    assert steps[-1].endswith("[v2]") and "eof_action=pass" in steps[-1]
