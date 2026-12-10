from studio.clip.select import profile_for, select_clips, windows


def test_long_source_keeps_a_short_window() -> None:
    profile = profile_for(30 * 60)
    assert profile["max_s"] == 60
    chosen, info = select_clips(windows(30 * 60), min_keep=profile["min_keep"], max_clips=profile["max_clips"])
    assert chosen
    assert info["selected"] <= profile["max_clips"]
    assert all(15 <= row["end_s"] - row["start_s"] <= 60 for row in chosen)


def test_low_scores_still_keep_the_minimum() -> None:
    rows = [{"id": 1, "start_s": 0, "final_score": 0.2}, {"id": 2, "start_s": 30, "final_score": 0.3}]
    chosen, info = select_clips(rows, min_keep=1, max_clips=6)
    assert info["fallback_selected"] == 1
    assert chosen[0]["id"] == 2
