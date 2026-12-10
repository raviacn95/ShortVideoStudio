from __future__ import annotations

import json
from pathlib import Path

from adapters.tts_mock import MockTTS
from studio.cli import main

ROOT = Path(__file__).resolve().parents[1]
CONFIGS = str(ROOT / "configs")


def _run(tmp_path: Path, monkeypatch, argv: list[str]) -> int:
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    return main(["--configs", CONFIGS, *argv])


def _job_id(tmp_path: Path) -> str:
    jobs = list((tmp_path / "jobs").iterdir())
    assert len(jobs) == 1
    return jobs[0].name


def test_voice_mock_dry_run(tmp_path: Path, monkeypatch) -> None:
    assert _run(tmp_path, monkeypatch, ["story", "--dry-run", "--topic", "ats keywords that beat filters"]) == 0
    job = _job_id(tmp_path)
    MockTTS.calls = 0
    assert _run(tmp_path, monkeypatch, ["voice", "--job", job, "--dry-run", "--provider", "mock"]) == 0
    audio = tmp_path / "jobs" / job / "audio"
    wav = audio / "voice.wav"
    words = json.loads((audio / "voice_words.json").read_text(encoding="utf-8"))
    meta = json.loads((audio / "voice_meta.json").read_text(encoding="utf-8"))
    assert wav.stat().st_size > 44
    assert words["words"]
    assert meta["provider"] == "mock"
    assert meta["ai_generated"] is True
    assert MockTTS.calls > 0


def test_consent_gate_fails_without_file(tmp_path: Path, monkeypatch) -> None:
    assert _run(tmp_path, monkeypatch, ["story", "--dry-run", "--topic", "ats keywords that beat filters"]) == 0
    job = _job_id(tmp_path)
    rc = _run(tmp_path, monkeypatch, ["voice", "--job", job, "--provider", "tts_clone", "--profile", "nobody"])
    assert rc == 1
    log = (tmp_path / "jobs" / job / "run.log").read_text(encoding="utf-8")
    assert "missing" in log.lower() or "consent" in log.lower()


def test_cache_hit(tmp_path: Path, monkeypatch) -> None:
    assert _run(tmp_path, monkeypatch, ["story", "--dry-run", "--topic", "ats keywords that beat filters"]) == 0
    job = _job_id(tmp_path)
    MockTTS.calls = 0
    assert _run(tmp_path, monkeypatch, ["voice", "--job", job, "--dry-run", "--provider", "mock", "--force"]) == 0
    first = MockTTS.calls
    assert first > 0
    MockTTS.calls = 0
    wav = tmp_path / "jobs" / job / "audio" / "voice.wav"
    wav.unlink()
    assert _run(tmp_path, monkeypatch, ["voice", "--job", job, "--dry-run", "--provider", "mock", "--force"]) == 0
    assert MockTTS.calls == 0
    assert wav.is_file() and wav.stat().st_size > 44
    meta = json.loads((tmp_path / "jobs" / job / "audio" / "voice_meta.json").read_text(encoding="utf-8"))
    assert meta["cache_hits"] >= first
    assert meta["cache_misses"] == 0



def test_whisper_word_times_land_on_the_voice_timeline() -> None:
    from studio.voice.engine import on_timeline

    clip_local = [{"word": "Round", "start": 0.05, "end": 0.4}, {"word": "windows", "start": 0.4, "end": 0.9}]
    moved = on_timeline(clip_local, 12.5)
    assert [(w["start"], w["end"]) for w in moved] == [(12.55, 12.9), (12.9, 13.4)]
    assert clip_local[0]["start"] == 0.05  # input left untouched


def test_captions_spell_the_script_not_whisper() -> None:
    from studio.voice.engine import script_words

    heard = [{"word": "towards", "start": 0.2, "end": 0.5}, {"word": "jetsapar", "start": 0.5, "end": 1.0}]
    assert [w["word"] for w in script_words(heard, "tore jets apart")] == ["tore", "jets", "apart"]
    assert script_words(heard, "tore apart")[1] == {"word": "apart", "start": 0.5, "end": 1.0}
