"""Rv Audio: the Hindi baritone narrator from the earlier crime-reel pipeline.

Edge TTS (hi-IN-MadhurNeural, free, needs network) speaks the line, then OpenVoice v2
converts the timbre to the Rv Audio speaker embedding (``voices/rv_audio``), then a
baritone EQ is applied. Rv Audio is a designed voice (VoiceStudio voice design), not a
recording of a real person, so it needs no consent record.

Missing OpenVoice checkpoint, embedding or network -> FatalStageError, and the voice chain
falls back to Kokoro.
"""
from __future__ import annotations

import asyncio
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import TYPE_CHECKING, Any

from studio.pipeline import FatalStageError
from studio.voice.engine import run_tts

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage

BASE_VOICE = "hi-IN-MadhurNeural"
SAMPLE_RATE = 24000      # the voice stage's working rate
TAU = 0.48               # OpenVoice conversion strength used by the original producer
EDGE_ATTEMPTS = 3
_CONVERT_LOCK = threading.Lock()  # one shared OpenVoice model; inference is serialised
_READY: dict[str, bool] = {}


class RvTTS:
    def __init__(self, voice: str = "", **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        rate = str(self.options.get("rv_rate") or ctx.stage_cfg.options.get("rv_rate") or "-4%")
        pitch = str(self.options.get("rv_pitch") or ctx.stage_cfg.options.get("rv_pitch") or "-6Hz")
        _load_converter()

        def speak(text: str, dest: Path, duration: float, **_kwargs: Any) -> None:
            with tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                _edge(text, work / "src.mp3", rate, pitch)
                _ffmpeg(["-i", str(work / "src.mp3"), "-ac", "1", "-ar", "48000", str(work / "src.wav")])
                with _CONVERT_LOCK:
                    from short_video_pipeline.voice.rv_openvoice_worker import convert_beat_worker

                    convert_beat_worker((0, str(work / "src.wav"), str(work / "rv.wav"), TAU))
                dest.parent.mkdir(parents=True, exist_ok=True)
                _ffmpeg(["-i", str(work / "rv.wav"), "-af", _eq(), "-ac", "1", "-ar", str(SAMPLE_RATE), "-c:a", "pcm_s16le", str(dest)])

        return run_tts(job, ctx, speak=speak, provider="tts_rv", profile=f"rv_audio@{rate}{pitch}", consent_hash=None)


def _load_converter() -> None:
    if _READY.get("ok"):
        return
    try:
        from short_video_pipeline.voice import indian_voice_engine as engine
        from short_video_pipeline.voice.rv_openvoice_worker import init_worker
    except ImportError as exc:
        raise FatalStageError(f"tts_rv: short_video_pipeline voice engine unavailable ({exc})") from exc
    rv_se = engine.RV_AUDIO_DIR / "rv_audio_se.pth"
    src_se = engine.RV_AUDIO_DIR / "hi_male_se.pth"
    if not (engine.OPENVOICE_CKPT_DIR / "checkpoint.pth").is_file() or not src_se.is_file():
        raise FatalStageError("tts_rv: OpenVoice checkpoint or voices/rv_audio/hi_male_se.pth missing")
    if not rv_se.is_file():
        engine._get_rv_openvoice_converter()  # extracts rv_audio_se.pth from reference_slice.wav once
    init_worker(str(engine.OPENVOICE_DIR), str(engine.OPENVOICE_CKPT_DIR), str(rv_se), str(src_se), 4)
    _READY["ok"] = True


def _edge(text: str, dest: Path, rate: str, pitch: str) -> None:
    try:
        import edge_tts
    except ImportError as exc:
        raise FatalStageError("tts_rv: package missing; run `pip install edge-tts`") from exc
    last = ""
    for _ in range(EDGE_ATTEMPTS):  # the free endpoint sometimes returns no audio once
        try:
            asyncio.run(edge_tts.Communicate(text, BASE_VOICE, rate=rate, pitch=pitch).save(str(dest)))
            if dest.is_file() and dest.stat().st_size > 0:
                return
        except Exception as exc:  # noqa: BLE001 - network or service hiccup: retry
            last = type(exc).__name__
    raise FatalStageError(f"tts_rv: Edge TTS gave no audio ({last})")


def _eq() -> str:
    from short_video_pipeline.voice.indian_voice_engine import get_vocal_eq_chain

    return get_vocal_eq_chain("hrithik_baritone")


def _ffmpeg(args: list[str]) -> None:
    proc = subprocess.run(["ffmpeg", "-v", "error", "-y", *args], capture_output=True, text=True)
    if proc.returncode != 0:
        raise FatalStageError(f"tts_rv: ffmpeg failed: {proc.stderr.strip()[:200]}")
