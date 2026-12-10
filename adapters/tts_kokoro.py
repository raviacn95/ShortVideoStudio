"""Kokoro TTS: a natural-sounding neural voice that runs fully offline on the CPU.

Uses kokoro-onnx (onnxruntime, no PyTorch). Model files live in ``models/kokoro/``
(or ``STUDIO_KOKORO_DIR``):

    kokoro-v1.0.int8.onnx  (~92 MB)   voices-v1.0.bin  (~28 MB)
    https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0

Kokoro-82M weights are Apache-2.0. If the package or the files are missing the
stage fails and the voice chain falls back to ``tts_basic`` (Windows SAPI).
"""
from __future__ import annotations

import os
import threading
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

from adapters.tts_basic import _sapi_rate
from studio.lang import espeak_lang, is_hindi
from studio.pipeline import FatalStageError
from studio.voice.engine import run_tts

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage

MODEL_FILE = "kokoro-v1.0.int8.onnx"
VOICES_FILE = "voices-v1.0.bin"
TONE_VOICES = {"neutral": "am_michael", "dramatic": "am_onyx", "childlike": "af_bella"}
SAMPLE_RATE = 24000          # Kokoro's native rate, the same rate the voice stage uses
_BASE_SPEED = 1.1            # short-form pace: Kokoro's 1.0 reads slow for Reels/Shorts
_SPEED_PER_RATE_STEP = 0.07  # one SAPI rate step (-2..2) -> Kokoro speed 0.96..1.24
_PARALLEL_LINES = 4          # the voice engine speaks this many lines at once (PARALLEL_PROVIDERS)
_PHONEMIZE_LOCK = threading.Lock()  # espeak-ng is not thread-safe; ONNX inference is


class KokoroTTS:
    def __init__(self, voice: str = "", **options: Any) -> None:
        self.voice = voice
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        tone = str(self.options.get("tone") or ctx.stage_cfg.options.get("tone") or "neutral")
        voices = {**TONE_VOICES, **(self.options.get("kokoro_voices") or ctx.stage_cfg.options.get("kokoro_voices") or {})}
        model_dir = model_dir_for(ctx.cfg)
        engine = _engine(str(model_dir))
        known = set(engine.get_voices())
        voice = pick_voice(str(job.params.get("profile") or self.voice), tone, voices, known)

        def speak(text: str, dest: Path, duration: float, **kwargs: Any) -> None:
            role = str(kwargs.get("role") or "hook")
            bias = int((kwargs.get("prosody") or {}).get(role, 0))
            rate = max(-2, min(2, _sapi_rate(text, duration, tone) + bias))
            line_voice = voices.get("hindi", "hm_omega") if is_hindi(text) else voice
            _speak(engine, text, dest, line_voice, speed_for(rate))

        # The base speed is part of the cache key: changing the pace must not reuse old clips.
        return run_tts(job, ctx, speak=speak, provider="tts_kokoro", profile=f"{voice}@{_BASE_SPEED}", consent_hash=None)


def model_dir_for(cfg: Any) -> Path:
    env = os.environ.get("STUDIO_KOKORO_DIR")
    candidates = [Path(env)] if env else []
    candidates += [Path(cfg.home) / "models" / "kokoro", Path(cfg.root) / "models" / "kokoro"]
    for folder in candidates:
        if (folder / MODEL_FILE).is_file() and (folder / VOICES_FILE).is_file():
            return folder
    looked = ", ".join(p.as_posix() for p in candidates)
    raise FatalStageError(f"tts_kokoro: model files {MODEL_FILE} + {VOICES_FILE} not found (looked in {looked})")


def pick_voice(profile: str, tone: str, voices: dict[str, str], known: set[str]) -> str:
    if profile in known:
        return profile
    voice = voices.get(tone) or voices["neutral"]
    if voice not in known:
        raise FatalStageError(f"tts_kokoro: unknown voice {voice!r}")
    return voice


def speed_for(rate: int) -> float:
    return round(_BASE_SPEED + _SPEED_PER_RATE_STEP * max(-2, min(2, rate)), 2)


@lru_cache(maxsize=1)
def _engine(model_dir: str) -> Any:
    try:
        from kokoro_onnx import Kokoro
    except ImportError as exc:
        raise FatalStageError("tts_kokoro: package missing; run `pip install kokoro-onnx`") from exc
    import onnxruntime as ort

    folder = Path(model_dir)
    options = ort.SessionOptions()
    # Split the cores between the lines spoken side by side: 4 lines x 4 threads
    # measured 1.7x faster than one line on all 16 cores.
    options.intra_op_num_threads = max(1, (os.cpu_count() or 4) // _PARALLEL_LINES)
    session = ort.InferenceSession(str(folder / MODEL_FILE), options, providers=["CPUExecutionProvider"])
    return Kokoro.from_session(session, str(folder / VOICES_FILE))


def _speak(engine: Any, text: str, dest: Path, voice: str, speed: float) -> None:
    import soundfile as sf

    dest.parent.mkdir(parents=True, exist_ok=True)
    with _PHONEMIZE_LOCK:
        phonemes = engine.tokenizer.phonemize(text, espeak_lang(text))
    samples, rate = engine.create(phonemes, voice=voice, speed=speed, is_phonemes=True)
    if rate != SAMPLE_RATE or len(samples) == 0:
        raise FatalStageError(f"tts_kokoro: unexpected output ({len(samples)} samples at {rate} Hz)")
    sf.write(str(dest), samples, SAMPLE_RATE, subtype="PCM_16")
