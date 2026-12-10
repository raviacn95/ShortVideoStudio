from __future__ import annotations

from pathlib import Path

import pytest

from studio.config import load_config, validate
from studio.story.generate import MIN_SPOKEN_WORDS, generate, spoken_words
from studio.story.templates import parse_topic, template_for

ROOT = Path(__file__).resolve().parents[1]
TOPICS = [
    "Why Skyscrapers Are Designed To Sway",
    "how bees make honey",
    "Roman concrete",
    "What NASA found on Mars",
    "The Rescue Of The 33 Chilean Miners",
]


@pytest.fixture(scope="module")
def cfg():
    return load_config(ROOT / "configs")


def test_parse_topic_splits_question_and_keeps_acronyms() -> None:
    t = parse_topic("Why Skyscrapers Are Designed To Sway")
    assert (t.wh, t.claim, t.subject) == ("why", "skyscrapers are designed to sway", "skyscrapers designed sway")
    assert t.noun == "Why Skyscrapers Are Designed"
    assert parse_topic("What NASA Found On Mars").claim == "NASA found on mars"
    assert parse_topic("Roman concrete").wh is None


@pytest.mark.parametrize("topic", TOPICS)
def test_explainer_script_passes_every_gate_without_ai(cfg, topic: str) -> None:
    data = generate(topic, cfg.series_cfg("explainer"), series_id="explainer", use_ollama=False)
    assert not data.get("gate_errors")
    assert spoken_words(data) >= MIN_SPOKEN_WORDS
    lines = [b["line"] for b in data["beats"]]
    assert len(set(lines)) == len(lines)
    assert not any("career coach" in b["visual_prompt"] for b in data["beats"])
    subject = parse_topic(topic).subject
    assert all(b["visual_prompt"].startswith(subject) for b in data["beats"])


def test_explainer_lines_answer_the_question(cfg) -> None:
    data = generate("Why Skyscrapers Are Designed To Sway", cfg.series_cfg("explainer"), series_id="explainer")
    assert data["hook"]["text"].lower().endswith("skyscrapers are designed to sway.")
    assert data["payoff"] == "That is why skyscrapers are designed to sway."


def test_coach_template_is_unchanged(cfg) -> None:
    data = generate("ats keywords that beat filters", cfg.series_cfg("job-hunt-hacks"), series_id="job-hunt-hacks")
    texts = [h["text"] for h in data["hook_variants"]]
    assert texts == ["Your ats keywords that beat is why they skip.", "One change fixed ats keywords that beat.", "Ats keywords that beat only worked after this."]
    assert data["beats"][1]["line"] == "The same ats keywords that beat snag showed up again."


def test_unknown_template_is_rejected(cfg) -> None:
    with pytest.raises(ValueError):
        template_for({"template": "nope"})
    bad = dict(cfg.series["series"]["explainer"], template="nope")
    cfg.series["series"]["broken"] = bad
    try:
        errors, _ = validate(cfg)
    finally:
        del cfg.series["series"]["broken"]
    assert any("series.broken.template" in e for e in errors)


def test_freestock_retries_with_shorter_subject() -> None:
    from adapters.freestock import _queries

    beat = {"visual_query": "skyscrapers designed sway"}
    assert _queries(beat, "skyscrapers designed sway, striking establishing shot.") == [
        "skyscrapers designed sway",
        "skyscrapers designed",
        "skyscrapers",
    ]
    assert _queries({}, "daylight") == ["daylight"]
    assert _queries({"visual_query": "ats"}, "friendly career coach") == ["friendly career coach"]


def test_save_still_never_reuses_a_picture(tmp_path, monkeypatch) -> None:
    from studio.visuals import freestock as fs

    hits = [fs.StockStill(f"https://x/{i}.jpg", "openverse", "cc0", "", "", "skyscraper") for i in range(2)]
    monkeypatch.setattr(fs, "search_stills", lambda *_a, **_k: hits)
    monkeypatch.setattr(fs, "_download", lambda url, dest: dest.write_bytes(b"x" * 64))
    used: set[str] = set()
    first = fs.save_still("skyscraper", tmp_path / "a.jpg", "", used)
    second = fs.save_still("skyscraper", tmp_path / "b.jpg", "", used)
    assert first.url != second.url
    with pytest.raises(OSError):
        fs.save_still("skyscraper", tmp_path / "c.jpg", "", used)
