from studio.assemble.sfx import semantic_cuts


def test_semantic_cuts_skips_flat_cuts() -> None:
    beats = [
        {"role": "hook", "shot_type": "close", "tension": 55},
        {"role": "tension", "shot_type": "wide", "tension": 40},
        {"role": "escalation", "shot_type": "medium", "tension": 85},
        {"role": "payoff", "shot_type": "text-punch", "tension": 100},
    ]
    whoosh, riser, boom = semantic_cuts(beats, [3.0, 3.0, 3.0, 3.0], 0.15)
    assert len(whoosh) < 3
    assert riser
    assert boom