from adapters.zero_dollar import cuts_on_beat


def test_cuts_within_120ms_pass() -> None:
    verdict = cuts_on_beat([0.5, 1.0], bpm=120)
    assert verdict["ok"] is True
    assert verdict["worst_ms"] == 0.0


def test_a_cut_200ms_off_the_beat_fails() -> None:
    verdict = cuts_on_beat([0.2], bpm=120)
    assert verdict["ok"] is False
    assert verdict["worst_ms"] == 200.0
