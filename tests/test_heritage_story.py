"""Story video cut from the heritage animations: script, timeline and caption timing."""
from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("make_heritage_story", ROOT / "scripts" / "make_heritage_story.py")
hs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hs)


def test_story_uses_known_sites_once_each():
    story = hs.load_story("chidiya")

    sites = [scene["site"] for scene in story["scenes"]]

    assert len(sites) == len(set(sites)) >= 6
    assert set(sites) <= set(hs.diorama_module().HERITAGE)
    assert all(scene["hi"].strip() for scene in story["scenes"])


def test_unknown_story_names_the_choices():
    with pytest.raises(ValueError, match="chidiya"):
        hs.load_story("nope")


def test_timeline_places_every_line_inside_its_own_scene():
    plan = hs.timeline([2.0, 3.0, 1.5])

    assert plan[0]["start"] == 0.0
    for scene, spoken in zip(plan, [2.0, 3.0, 1.5]):
        assert scene["start"] < scene["voice_at"]
        assert scene["voice_at"] + spoken < scene["start"] + scene["seconds"]
    assert plan[1]["start"] == pytest.approx(plan[0]["seconds"])
    assert plan[-1]["seconds"] - 1.5 > plan[0]["seconds"] - 2.0, "the ending holds longer"


def test_word_times_follow_the_spoken_letters():
    words = hs.word_times("साँची के स्तूप", 1.0, 3.0)

    assert [w["word"] for w in words] == ["साँची", "के", "स्तूप"]
    assert words[0]["start"] == 1.0
    assert words[-1]["end"] == pytest.approx(4.0)
    assert words[0]["end"] - words[0]["start"] > words[1]["end"] - words[1]["start"]
    assert all(a["end"] == pytest.approx(b["start"]) for a, b in zip(words, words[1:]))


def test_captions_never_join_two_lines():
    lines = [hs.word_times("एक दो", 0.4, 1.0), hs.word_times("तीन चार पाँच", 2.4, 1.5)]

    ass = hs.captions(lines)

    events = [row for row in ass.splitlines() if row.startswith("Dialogue:")]
    assert len(events) == 2
    assert "एक" in events[0] and "तीन" not in events[0]
    assert ass.count("[Events]") == 1
    assert re.search(r"Style: Caption,Nirmala UI,", ass)


def test_mix_command_delays_each_voice_line_to_its_scene():
    plan = hs.timeline([2.0, 3.0])

    command = hs.ffmpeg_command([Path("a.mp4"), Path("b.mp4")], [Path("a.wav"), Path("b.wav")],
                                Path("music.mp3"), plan, Path("out.mp4"))

    graph = command[command.index("-filter_complex") + 1]
    assert f"adelay={round(plan[1]['voice_at'] * 1000)}:all=1" in graph
    assert f"offset={plan[1]['start'] - hs.FADE:.3f}" in graph
    assert "loudnorm" in graph and "subtitles=captions.ass" in graph


@pytest.mark.parametrize("line,expected", [
    ("एक दो तीन चार पाँच छह", ["एक दो तीन", "चार पाँच छह"]),
    ("एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह", ["एक दो तीन चार", "पाँच छह सात आठ", "नौ दस ग्यारह"]),
    ("एक दो तीन। चार पाँच छह सात?", ["एक दो तीन।", "चार पाँच छह सात?"]),
])
def test_phrases_are_even_and_stop_at_sentence_ends(line, expected):
    phrases = hs.phrases(hs.word_times(line, 0.0, 5.0))

    assert [" ".join(w["word"] for w in phrase) for phrase in phrases] == expected


def test_a_pause_in_the_line_is_given_its_time():
    plain = hs.word_times("कमल कमल कमल", 0.0, 3.0)
    paused = hs.word_times("कमल कमल। कमल", 0.0, 3.0)

    assert paused[2]["start"] > plain[2]["start"]
