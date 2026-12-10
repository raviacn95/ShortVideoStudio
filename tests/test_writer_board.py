from __future__ import annotations

import json

from studio.qa.viral_checks import loop_seam
from studio.story.preflight import check
from studio.story.viral_rules import lint
from studio.story.writer_board import extras, normalize, resize, roles_for
from studio.visuals.cinema import callout_layer, callout_tone

SERIES = {"language": "en-US", "viral_rules": True, "structure": {"min_s": 30, "max_s": 55, "scene_max_s": 4.0}}


def _board(n: int = 10) -> dict:
    lines = [
        "You stack rocks across a cold stream.", "But water slips between every single gap.",
        "So you pack mud into the cracks.", "Now the pond rises and floods your farm.",
        "But a wooden gate lets extra water out.", "Still, the water just sits there doing nothing.",
        "So you add a spinning wheel underneath.", "The wheel turns a magnet inside copper wire.",
        "Suddenly a bulb glows in your tiny hut.", "You just built a hydro power dam.",
        "Each river town copied your clever idea.", "Now every valley hums with cheap light.",
    ]
    beats = [{"line": line, "visual": "stick figure", "image": f"a stickman beat {i} pushing a giant lever"} for i, line in enumerate(lines[:n])]
    beats[2] = {**beats[2], "callout": "0.2s DELAY", "pause_s": 0.4, "sfx": "boom", "lighting": "sunset", "metaphor": True}
    return {"topic": "t", "hooks": ["a", "b", "c"], "beats": beats}


def test_atomic_beats_become_parallel_maps() -> None:
    data = normalize(_board())
    assert len(data["lines"]) == len(data["visuals"]) == 10
    assert data["callouts"] == {"2": "0.2s DELAY"} and data["pauses"] == {"2": 0.4}
    assert data["ai_images"]["9"] == "a stickman beat 9 pushing a giant lever" and data["metaphors"] == [2]
    assert extras(data, 10) == {"sfx": {2: "boom"}, "lighting": {2: "sunset"}}
    assert extras({"sfx": {"1": "kazoo"}}, 10) == {}  # unknown kinds are dropped


def test_roles_and_resize_follow_the_writer_count() -> None:
    assert roles_for(9) == ["hook", "tension", "tension", "tension", "escalation", "escalation", "escalation", "payoff", "cta"]
    proto = [{"id": 0, "role": "hook", "camera": "push"}, {"id": 1, "role": "tension", "camera": "close"}, {"id": 2, "role": "escalation"}, {"id": 3, "role": "payoff"}, {"id": 4, "role": "cta"}]
    out = resize(proto, 12)
    assert [b["id"] for b in out] == list(range(12)) and out[1]["camera"] == "close" and out[-1]["role"] == "cta"
    out[1]["camera"] = "x"
    assert proto[1]["camera"] == "close"  # copies, not shared dicts


def test_repeated_line_is_a_hard_issue() -> None:
    issues = lint(["You poke your ribs.", "Nothing happens when you tickle yourself.", "Nothing happens when you tickle yourself again.", "So."])
    assert any(i.rule == "repeat" and i.line == 2 and i.hard for i in issues)


def test_preflight_errors_and_warnings() -> None:
    good = normalize(_board())
    errors, _ = check(good, SERIES)
    assert errors == []
    short = normalize(_board(8))
    assert any("9-12 beats" in e for e in check(short, SERIES)[0])
    hindi = {**good, "lines": ["गाँव का डॉन"] * 10}
    assert any("series language" in e for e in check(hindi, SERIES)[0])
    no_gag = {**good, "metaphors": [], "ai_images": {str(i): "a stickman walking" for i in range(10)}}
    assert any("metaphors" in e for e in check(no_gag, SERIES)[0])
    vague = {**good, "callouts": {"3": "A TINY DELAY"}}
    assert any("vague" in w for w in check(vague, SERIES)[1])


def test_hud_card_tones_and_band() -> None:
    assert callout_tone("0.2s DELAY") == "data" and callout_tone("IMPOSSIBLE?") == "fail"
    assert callout_tone("BRAIN: MUTE", "reveal") == "data"
    _rgb, _a, (x0, y0, x1, y1) = callout_layer("0.2s DELAY", 1080, 1920, "data")
    assert 260 <= y0 and y1 <= 520 and 80 <= x0 and x1 <= 1000


def test_loop_seam_gate(tmp_path) -> None:
    (tmp_path / "audio").mkdir()
    (tmp_path / "audio" / "voice_words.json").write_text(json.dumps({"words": [{"word": "a", "start": 0.0, "end": 0.4}, {"word": "b", "start": 0.5, "end": 9.8}]}))
    assert loop_seam(tmp_path, 9.95, True, "assemble")["pass"]
    assert not loop_seam(tmp_path, 10.6, True, "assemble")["pass"]
    assert loop_seam(tmp_path, 10.6, False, "assemble")["pass"]
