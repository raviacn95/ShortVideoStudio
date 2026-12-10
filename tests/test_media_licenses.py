from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from adapters.last30days import _env
from studio.assemble.licenses import license_problem, licensed


def _cfg(home: Path) -> SimpleNamespace:
    return SimpleNamespace(home=home, root=home)


def test_unlicensed_media_is_skipped_not_fatal(tmp_path: Path) -> None:
    sfx = tmp_path / "assets" / "sfx"
    sfx.mkdir(parents=True)
    (sfx / "stray.wav").write_bytes(b"RIFF")
    (sfx / "bad.wav").write_bytes(b"RIFF")
    (sfx / "bad.license.json").write_text(json.dumps({"source": "x", "license": "y", "commercial_use": False}), encoding="utf-8")
    (sfx / "good.wav").write_bytes(b"RIFF")
    (sfx / "good.license.json").write_text(json.dumps({"source": "x", "license": "CC0", "commercial_use": True}), encoding="utf-8")

    assert [p.name for p in licensed(_cfg(tmp_path), "sfx")] == ["good.wav"]
    assert license_problem(sfx / "stray.wav") == "no sibling .license.json"
    assert "commercial_use" in (license_problem(sfx / "bad.wav") or "")


def test_research_planner_llm_is_off_without_ai(monkeypatch) -> None:
    monkeypatch.delenv("LAST30DAYS_REASONING_PROVIDER", raising=False)
    assert _env(use_llm=False)["LAST30DAYS_REASONING_PROVIDER"] == "off"
    assert "LAST30DAYS_REASONING_PROVIDER" not in _env(use_llm=True)
