from __future__ import annotations

import json
from pathlib import Path

import pytest

from studio.ai import is_ai, plan_chain, resolve_mode, uses_llm, validate_ai
from studio.auto import stage_override
from studio.cli import main
from studio.config import ConfigError, load_config
from studio.pipeline import RunOptions, Runner

ROOT = Path(__file__).resolve().parents[1]
CONFIGS = ROOT / "configs"
TOPIC = "ats keywords that beat filters"


@pytest.fixture()
def cfg(monkeypatch):
    monkeypatch.delenv("STUDIO_AI", raising=False)
    return load_config(CONFIGS)


class _Stage:
    def __init__(self, name: str) -> None:
        self.name = name


class _Job:
    mode = "reel"

    def __init__(self, path: Path | None = None) -> None:
        self.dir = path or Path(".")


def _chain(cfg, stage: str, mode: str, **opts) -> list[str]:
    runner = Runner(cfg, store=None)  # type: ignore[arg-type]
    options = RunOptions(quality="draft", ai_mode=mode, **opts)
    return runner._chain(_Job(), _Stage(stage), cfg.stages[stage], options, mode)


def _run(tmp_path: Path, monkeypatch, argv: list[str]) -> int:
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    return main(["--configs", str(CONFIGS), *argv])


def _no_ai(monkeypatch) -> None:
    def refuse(*_args, **_kwargs):
        raise AssertionError("an AI model was called")

    monkeypatch.setattr("studio.story.ollama_lines._chat", refuse)


# --- mode resolution -------------------------------------------------------

def test_mode_precedence_cli_over_env_over_config(cfg, monkeypatch) -> None:
    assert resolve_mode(cfg) == "auto"
    monkeypatch.setenv("STUDIO_AI", "OFF")
    assert resolve_mode(cfg) == "off"
    assert resolve_mode(cfg, "on") == "on"


def test_bad_mode_is_a_config_error(cfg, monkeypatch) -> None:
    monkeypatch.setenv("STUDIO_AI", "maybe")
    with pytest.raises(ConfigError):
        resolve_mode(cfg)


def test_llm_only_outside_off_and_dry_run() -> None:
    assert uses_llm("auto", dry_run=False)
    assert uses_llm("on", dry_run=False)
    assert not uses_llm("off", dry_run=False)
    assert not uses_llm("auto", dry_run=True)


def test_shipped_config_ai_block_is_valid(cfg) -> None:
    assert validate_ai(cfg) == []
    assert is_ai(cfg, "veo") and not is_ai(cfg, "freestock")


# --- provider chains ---------------------------------------------------------

def test_auto_appends_non_ai_fallbacks(cfg) -> None:
    assert _chain(cfg, "visuals", "auto") == ["freestock", "kenburns"]
    assert _chain(cfg, "story", "auto") == ["story_local"]


def test_off_drops_every_ai_provider(cfg) -> None:
    chain = plan_chain(cfg, "visuals", "veo", "off", ["kling", "pollinations", "freestock"])
    assert chain == ["freestock", "kenburns"]
    assert not any(is_ai(cfg, name) for name in chain)


def test_off_without_non_ai_provider_fails_loudly(cfg) -> None:
    with pytest.raises(ConfigError, match="no non-AI provider"):
        plan_chain(cfg, "qa", "veo", "off")


def test_on_uses_ai_stage_provider_without_fallback(cfg) -> None:
    chain = _chain(cfg, "visuals", "on")
    assert chain[0] == "veo"
    assert "kenburns" not in chain


def test_dry_run_never_swaps_in_ai(cfg) -> None:
    assert _chain(cfg, "visuals", "on", dry_run=True) == ["freestock"]


def test_explicit_ai_provider_with_ai_off_is_refused(cfg) -> None:
    with pytest.raises(ConfigError, match="ai mode is off"):
        _chain(cfg, "visuals", "off", provider_override="veo")


# --- studio auto overrides ---------------------------------------------------

def test_auto_command_uses_ai_only_when_ready(tmp_path: Path, monkeypatch) -> None:
    for key in ("GEMINI_API_KEY", "KLING_API_KEY", "HIGGSFIELD_API_KEY_ID", "HIGGSFIELD_API_KEY_SECRET"):
        monkeypatch.delenv(key, raising=False)
    job = _Job(tmp_path)
    assert stage_override(job, "auto", "visuals") is None
    assert stage_override(job, "auto", "voice") is None
    assert stage_override(job, "off", "voice") is None
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    assert stage_override(job, "auto", "visuals") == "veo"
    assert stage_override(job, "off", "visuals") is None
    assert stage_override(job, "on", "voice") == "tts_clone"


# --- end to end --------------------------------------------------------------

def test_ai_off_story_never_calls_a_model(tmp_path: Path, monkeypatch) -> None:
    _no_ai(monkeypatch)
    monkeypatch.setattr("adapters.story_local.research_topic", lambda _t, p, **_k: {"skipped": True})
    assert _run(tmp_path, monkeypatch, ["--ai", "off", "story", "--topic", TOPIC]) == 0
    job_dir = next((tmp_path / "jobs").iterdir())
    script = json.loads((job_dir / "script.json").read_text(encoding="utf-8"))
    assert script["judge"] == "rubric" and script["ai_mode"] == "off" and "writer" not in script


def test_ai_on_story_stops_when_ollama_is_down(tmp_path: Path, monkeypatch) -> None:
    def down(*_args, **_kwargs):
        raise OSError("ollama down")

    monkeypatch.setattr("studio.story.ollama_lines._chat", down)
    monkeypatch.setattr("adapters.story_local.research_topic", lambda _t, p, **_k: {"skipped": True})
    assert _run(tmp_path, monkeypatch, ["--ai", "on", "story", "--topic", TOPIC]) == 1
    job_dir = next((tmp_path / "jobs").iterdir())
    assert "Ollama did not return script lines" in (job_dir / "run.log").read_text(encoding="utf-8")


def test_ai_auto_story_falls_back_to_rubric(tmp_path: Path, monkeypatch) -> None:
    def down(*_args, **_kwargs):
        raise OSError("ollama down")

    monkeypatch.setattr("studio.story.ollama_lines._chat", down)
    monkeypatch.setattr("adapters.story_local.research_topic", lambda _t, p, **_k: {"skipped": True})
    assert _run(tmp_path, monkeypatch, ["story", "--topic", TOPIC]) == 0


def test_ai_off_visuals_fall_back_to_offline_kenburns(tmp_path: Path, monkeypatch) -> None:
    from studio.pipeline import FatalStageError

    def offline(*_args, **_kwargs):
        raise FatalStageError("freestock: no network")

    _no_ai(monkeypatch)
    monkeypatch.setattr("adapters.freestock.FreeStock.run", offline)
    assert _run(tmp_path, monkeypatch, ["--ai", "off", "story", "--dry-run", "--topic", TOPIC]) == 0
    job = next((tmp_path / "jobs").iterdir()).name
    assert _run(tmp_path, monkeypatch, ["--ai", "off", "visuals", "--job", job, "--dry-run"]) == 0
    manifest = json.loads((tmp_path / "jobs" / job / "clips" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["provider"] == "kenburns"
    assert "stage_fallback" in (tmp_path / "jobs" / job / "run.log").read_text(encoding="utf-8")
