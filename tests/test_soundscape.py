import wave

from studio.assemble.bed import mix_filters
from studio.assemble.soundscape import pick_bed, plan_cues, write_soundscape


def test_bed_follows_the_topic():
    assert pick_bed(["Why an octopus has three hearts", "It swims in the deep sea."]) == "underwater"
    assert pick_bed(["Why airplane windows are round"]) == "cabin"
    assert pick_bed(["Why you cannot tickle yourself"]) is None  # no fitting setting: no bed at all


def test_cues_land_on_the_line_that_names_them():
    lines = ["An octopus has three hearts.", "Its blood is blue.", "Its main heart stops when it swims."]
    cues = plan_cues(lines, [2.0, 1.5, 2.5])
    assert cues == [("heartbeat", 0.0, 2.0), ("heartbeat", 3.5, 2.5)]


def test_soundscape_is_original_and_has_the_right_length(tmp_path):
    dest = tmp_path / "s.wav"
    meta = write_soundscape(dest, 3.0, "underwater", [("heartbeat", 0.5, 2.0), ("bubbles", 1.0, 1.0)])
    with wave.open(str(dest)) as handle:
        assert abs(handle.getnframes() / handle.getframerate() - 3.0) < 0.01
    assert meta["license"] == "original" and meta["commercial_use"] is True and meta["bed"] == "underwater"


def test_soundscape_skips_the_highpass_that_would_remove_heartbeats():
    plain = mix_filters(5.0, "anull", -22, -28, music=False, sfx=False, ambience=True, sidechain=False)
    scape = mix_filters(5.0, "anull", -22, -28, music=False, sfx=False, ambience=True, sidechain=False, ambience_af="volume=-14.0dB")
    assert any("highpass=f=140" in f for f in plain)
    assert not any("highpass" in f for f in scape) and any("volume=-14.0dB" in f for f in scape)
