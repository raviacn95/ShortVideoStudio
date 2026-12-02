from __future__ import annotations

import json
from pathlib import Path

from studio.cli import main

ROOT = Path(__file__).resolve().parents[1]
CONFIGS = str(ROOT / "configs")


def _run(tmp_path: Path, monkeypatch, argv: list[str]) -> int:
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    return main(["--configs", CONFIGS, *argv])


def _job_dir(tmp_path: Path) -> Path:
    jobs = list((tmp_path / "jobs").iterdir())
    assert len(jobs) == 1
    return jobs[0]


def test_stage2_story(tmp_path: Path, monkeypatch) -> None:
    rc = _run(tmp_path, monkeypatch, ["story", "--dry-run", "--topic", "ats keywords that beat filters"])
    assert rc == 0
    data = json.loads((_job_dir(tmp_path) / "script.json").read_text(encoding="utf-8"))
    assert len(data["hook_variants"]) == 3
    assert len(data["beats"]) >= 5
    assert len(data["hook"]["text"].split()) < 12
    total = sum(float(b["duration"]) for b in data["beats"])
    assert 20 <= total <= 45
    for beat in data["beats"]:
        assert 1.2 <= float(beat["duration"]) <= 4.0
        assert beat["line"] and beat["visual_prompt"] and beat["camera"] and beat["emotion"]
    assert data["disclosure"] == "AI-generated"
    assert data["hashtags"]
    hook = data["hook"]["text"].lower()
    assert any(word in hook for word in ("keyword", "filter", "ats"))
    assert "secret" not in hook and not hook.startswith("day ")
    assert "opening shot" in data["beats"][-1]["visual_prompt"].lower()
    for beat in data["beats"]:
        assert len(beat["line"].split()) / float(beat["duration"]) <= 3.0


def test_stage2_lyrics(tmp_path: Path, monkeypatch) -> None:
    rc = _run(
        tmp_path,
        monkeypatch,
        ["story", "--dry-run", "--mode", "lyrics", "--topic", "getting hired with no degree"],
    )
    assert rc == 0
    lyrics = json.loads((_job_dir(tmp_path) / "lyrics.json").read_text(encoding="utf-8"))
    assert lyrics["original"] is True
    assert {s["type"] for s in lyrics["sections"]} >= {"verse", "chorus", "bridge"}
