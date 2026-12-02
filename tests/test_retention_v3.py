from __future__ import annotations

import json
from pathlib import Path

import pytest

from studio.analytics.correlate import pearson
from studio.pipeline import FatalStageError
from studio.qa.gate import review
from studio.story.generate import enforce_word_floor, generate, spoken_words
from studio.story.retention import apply_retention, gate_a, gate_b, gate_c, gate_d, std
from studio.visuals.stockvideo import StockClip, prefer_motion


def _series() -> dict:
    import yaml

    root = Path(__file__).resolve().parents[1]
    data = yaml.safe_load((root / "configs" / "series.yaml").read_text(encoding="utf-8"))
    return data["series"]["job-hunt-hacks"]


def test_story_keeps_topic_hook_and_passes_gates() -> None:
    script = generate("ats keywords that beat filters", _series(), series_id="job-hunt-hacks")
    assert len(script["hook_variants"]) == 3
    assert "gate_errors" not in script
    plan = script["retention"]
    assert gate_a(plan, topic=script["topic"]) == []
    assert spoken_words(script) >= 60
    assert gate_b(script, min_words=60) == []
    assert gate_b(script) == []
    assert sum(float(beat["duration"]) for beat in script["beats"]) <= 45
    assert all(float(beat["duration"]) <= 4 for beat in script["beats"])
    shots = [
        {"id": beat["id"], "start": 0, "end": beat["duration"], "type": beat["shot_type"], "tension": beat["tension"]}
        for beat in script["beats"]
    ]
    cursor = 0.0
    for shot, beat in zip(shots, script["beats"], strict=True):
        shot["start"] = cursor
        shot["end"] = cursor + float(beat["duration"])
        cursor = shot["end"]
    assert gate_c(shots) == []
    assert std([shot["tension"] for shot in shots]) >= 12
    assert shots[-1]["tension"] < max(shot["tension"] for shot in shots)
    assert script["beats"][-1]["loop"] is True
    assert script["beats"][-1]["queries"]
    assert "opening shot" in script["beats"][-1]["visual_prompt"].lower()
    assert any(word in script["hook"]["text"].lower() for word in ("keyword", "filter", "ats"))


def test_gate_b_stem_echo_accepts_road_roads() -> None:
    script = {
        "beats": [
            {"role": "hook", "line": "Roman roads changed everything."},
            {"role": "tension", "line": "Miles had to be paved fast."},
            {"role": "escalation", "line": "So who paid for the stone?"},
            {"role": "payoff", "line": "Towns taxed grain for pavement."},
            {"role": "cta", "line": "Those roads still shape travel."},
        ]
    }
    assert gate_b(script, min_words=0) == []


def test_gate_a_rejects_banned_and_leak() -> None:
    plan = {
        "hook": "Did you know roads win",
        "open_loop": "The miles were the trap.",
        "surprise_moment": "The stone was local.",
        "mid_rehook": "So who paid for it?",
        "payoff": "Did you know roads win because towns did.",
        "loop_line": "Roads still win.",
    }
    issues = gate_a(plan, topic="roman roads")
    assert any("banned" in item for item in issues)
    assert any("leak" in item for item in issues)


def test_gate_d_allows_only_the_loop_reuse(tmp_path: Path) -> None:
    clip = tmp_path / "a.mp4"
    clip.write_bytes(b"x")
    other = tmp_path / "b.mp4"
    other.write_bytes(b"y")
    shots = [
        {"id": 0, "asset": {"id": "a", "path": str(clip), "source": "pexels"}},
        {"id": 1, "asset": {"id": "a", "path": str(clip), "source": "pexels"}},
        {"id": 2, "loop": True, "asset": {"id": "a", "path": str(clip), "source": "pexels"}},
        {"id": 3, "asset": {"id": "b", "path": str(other), "source": "procedural"}},
    ]
    report = gate_d(shots, Path.exists)
    assert any("reuses" in item for item in report["errors"])
    assert any("procedural" in item for item in report["warnings"])


def test_motion_prefers_the_alive_clip() -> None:
    still = StockClip("https://cdn.example/still.mp4", "pexels", "pexels", "A", "https://pexels.com/1", "rome road", 1080, 1920, 8)
    alive = StockClip("https://cdn.example/alive.mp4", "pexels", "pexels", "A", "https://pexels.com/2", "rome road crew", 1080, 1920, 8)
    wild = StockClip("https://cdn.example/wild.mp4", "pexels", "pexels", "A", "https://pexels.com/3", "rome road dust", 720, 1280, 8)
    chosen = prefer_motion(
        [still, wild, alive],
        "rome road",
        {still.url: 0.1, alive.url: 4.0, wild.url: 20.0},
    )
    assert chosen is alive


def test_loudness_stays_at_minus_14_and_speech_is_early() -> None:
    board = {"scenes": [{"id": 0, "on_screen": "roads"}]}
    assert review(board, 28, -14.2, 0.2) == []
    assert "speech_start" in review(board, 28, -14.2, 0.8)
    assert "duration" in review(board, 12, -14.0)
    assert "loudness" in review(board, 28, -16.5)


def test_retention_correlation_needs_eight_rows() -> None:
    assert pearson([1, 2, 3], [1, 2, 3]) > 0.99
    rows = [
        {"hook_text": "one two", "duration": 20, "metric": {"avg_watch_time": 10, "shares": 2}}
        for _ in range(3)
    ]
    from studio.analytics.correlate import correlations

    assert correlations(rows) == ["retention n=3 need 8"]


def test_judge_falls_back_and_dry_run_stays_offline(monkeypatch) -> None:
    def down(*_args, **_kwargs):
        raise AssertionError("network")

    monkeypatch.setattr("studio.story.ollama_lines._chat", down)
    offline = generate("ats keywords that beat filters", _series(), series_id="job-hunt-hacks", use_ollama=False)
    assert offline["judge"] == "rubric"

    def missing(*_args, **_kwargs):
        raise OSError("ollama down")

    monkeypatch.setattr("studio.story.ollama_lines._chat", missing)
    fallback = generate("ats keywords that beat filters", _series(), series_id="job-hunt-hacks", use_ollama=True)
    assert fallback["judge"] == "rubric"
    assert fallback["hook"]["text"]


def test_judge_cache_skips_the_second_call(tmp_path: Path, monkeypatch) -> None:
    calls = {"n": 0}

    def judged(hooks: list[str], _topic: str) -> dict:
        calls["n"] += 1
        return {
            "model": "qwen2.5:3b",
            "scores": [
                {"index": 0, "curiosity": 2, "clarity": 2, "pass": True},
                {"index": 1, "curiosity": 9, "clarity": 9, "pass": True},
                {"index": 2, "curiosity": 3, "clarity": 3, "pass": True},
            ],
        }

    monkeypatch.setattr("studio.story.ollama_lines.ollama_lines", lambda *_a, **_k: None)
    monkeypatch.setattr("studio.story.ollama_lines.judge_hooks", judged)
    cache = tmp_path / "hook_judge.json"
    first = generate("ats keywords that beat filters", _series(), series_id="job-hunt-hacks", use_ollama=True, judge_cache=cache)
    second = generate("ats keywords that beat filters", _series(), series_id="job-hunt-hacks", use_ollama=True, judge_cache=cache)
    assert calls["n"] == 1
    assert cache.is_file()
    assert first["hook"]["variant"] == 1
    assert second["hook"]["text"] == first["hook"]["text"]
    assert first["beats"][0]["line"] == first["hook"]["text"]


def test_under_60_words_fail_inside_the_duration_cap() -> None:
    import copy

    series = copy.deepcopy(_series())
    series["structure"]["min_s"] = 8
    series["structure"]["max_s"] = 12
    script = generate("ats keywords that beat filters", series, series_id="job-hunt-hacks")
    total = sum(float(beat["duration"]) for beat in script["beats"])
    assert 8 <= total <= 12
    assert all(1.2 <= float(beat["duration"]) <= 4 for beat in script["beats"])
    words = spoken_words(script)
    if words >= 60:
        return
    with pytest.raises(FatalStageError, match="12"):
        enforce_word_floor(script, series["structure"], mode="reel")


def test_bad_plan_is_rejected() -> None:
    script = {
        "hook_variants": [{"text": "Hello there friend", "score": 1}],
        "beats": [
            {"id": 0, "role": "hook", "line": "Hello there friend", "duration": 2, "visual_prompt": "room"},
            {"id": 1, "role": "tension", "line": "Nothing happens yet today.", "duration": 2, "visual_prompt": "room"},
            {"id": 2, "role": "escalation", "line": "Still nothing happens today.", "duration": 2, "visual_prompt": "room"},
            {"id": 3, "role": "payoff", "line": "The end is the same.", "duration": 2, "visual_prompt": "room"},
            {"id": 4, "role": "cta", "line": "Leave it there now.", "duration": 2, "visual_prompt": "room"},
        ],
    }
    errors = apply_retention(script, "roman concrete", hook_max=9)
    assert errors
