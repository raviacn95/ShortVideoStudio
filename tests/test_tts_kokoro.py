from __future__ import annotations

import wave
from pathlib import Path
from types import SimpleNamespace

import pytest

from adapters.tts_kokoro import MODEL_FILE, TONE_VOICES, VOICES_FILE, _engine, _speak, model_dir_for, pick_voice, speed_for
from studio.config import load_config
from studio.pipeline import FatalStageError, RunOptions, Runner

ROOT = Path(__file__).resolve().parents[1]
KNOWN = {"am_michael", "am_onyx", "af_bella", "bf_emma"}


def test_speed_follows_the_rate_step_and_is_clamped() -> None:
    assert speed_for(0) == 1.1
    assert speed_for(2) == 1.24 and speed_for(9) == 1.24
    assert speed_for(-2) == 0.96


def test_voice_comes_from_profile_then_tone() -> None:
    assert pick_voice("bf_emma", "neutral", TONE_VOICES, KNOWN) == "bf_emma"
    assert pick_voice("default", "dramatic", TONE_VOICES, KNOWN) == "am_onyx"
    assert pick_voice("default", "whisper", TONE_VOICES, KNOWN) == "am_michael"
    with pytest.raises(FatalStageError, match="unknown voice"):
        pick_voice("default", "neutral", {"neutral": "zz_nobody"}, KNOWN)


def test_missing_model_files_fail_the_stage(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("STUDIO_KOKORO_DIR", raising=False)
    with pytest.raises(FatalStageError, match="model files"):
        model_dir_for(SimpleNamespace(home=tmp_path, root=tmp_path))
    folder = tmp_path / "k"
    folder.mkdir()
    (folder / MODEL_FILE).write_bytes(b"x")
    (folder / VOICES_FILE).write_bytes(b"x")
    monkeypatch.setenv("STUDIO_KOKORO_DIR", str(folder))
    assert model_dir_for(SimpleNamespace(home=tmp_path, root=tmp_path)) == folder


def test_voice_chain_is_kokoro_then_sapi(monkeypatch) -> None:
    monkeypatch.delenv("STUDIO_AI", raising=False)
    cfg = load_config(ROOT / "configs")
    runner = Runner(cfg, store=None)  # type: ignore[arg-type]
    stage = SimpleNamespace(name="voice")
    job = SimpleNamespace(mode="reel", dir=Path("."))
    for mode in ("auto", "off"):
        chain = runner._chain(job, stage, cfg.stages["voice"], RunOptions(quality="draft", ai_mode=mode), mode)
        assert chain == ["tts_kokoro", "tts_basic"]


@pytest.mark.skipif(not (ROOT / "models" / "kokoro" / MODEL_FILE).is_file(), reason="Kokoro model files not downloaded")
def test_real_kokoro_writes_a_24k_mono_wav(tmp_path: Path) -> None:
    dest = tmp_path / "line.wav"
    _speak(_engine(str(ROOT / "models" / "kokoro")), "This voice runs offline.", dest, "am_michael", 1.0)
    with wave.open(str(dest)) as handle:
        assert handle.getframerate() == 24000 and handle.getnchannels() == 1
        assert handle.getnframes() / 24000 > 0.8
