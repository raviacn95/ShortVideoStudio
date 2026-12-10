from __future__ import annotations

import subprocess
import threading
from pathlib import Path
from typing import TYPE_CHECKING, Any

from studio.pipeline import FatalStageError
from studio.voice.engine import WPS, run_tts
from studio.voice.wavutil import ffmpeg_bin, write_silence

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage


_PYTTSX3_LOCK = threading.Lock()


class BasicTTS:
    def __init__(self, voice: str = "default", **options: Any) -> None:
        self.voice = voice
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        profile = str(job.params.get("profile") or self.voice)

        tone = str(self.options.get("tone") or ctx.stage_cfg.options.get("tone") or "neutral")

        def speak(text: str, dest: Path, duration: float, **kwargs: Any) -> None:
            role = str(kwargs.get("role") or "hook")
            prosody = kwargs.get("prosody") or {}
            _speak_cpu(text, dest, duration, profile, tone, role, prosody)

        return run_tts(job, ctx, speak=speak, provider="tts_basic", profile=profile, consent_hash=None)


def _speak_cpu(
    text: str,
    dest: Path,
    duration: float,
    profile: str,
    tone: str = "neutral",
    role: str = "hook",
    prosody: dict[str, Any] | None = None,
) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".sapi.wav")
    beat_bias = int((prosody or {}).get(role, 0))
    rate = max(-2, min(2, _sapi_rate(text, duration, tone) + beat_bias))
    if _sapi(text, tmp, rate, profile):
        _resample(tmp, dest)
        tmp.unlink(missing_ok=True)
        return
    if _pyttsx3(text, dest, rate):
        return
    raise FatalStageError("tts_basic: no local TTS (Windows SAPI / pyttsx3) available")


def _sapi_rate(text: str, duration: float, tone: str = "neutral") -> int:
    bias = {"childlike": 1, "dramatic": -1}.get(tone, 0)
    natural = max(0.4, len(text.split()) / WPS)
    factor = duration / natural
    if abs(factor - 1.0) > 0.12:
        return max(-2, min(2, bias))
    return max(-2, min(2, round((factor - 1.0) * 10) + bias))


def _sapi(text: str, dest: Path, rate: int, profile: str) -> bool:
    ps = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        f"$s.Rate = {rate}; "
        + (f"$s.SelectVoice('{_esc(profile)}'); " if profile not in {"default", "mock"} else "")
        + f"$s.SetOutputToWaveFile('{_esc(str(dest))}'); "
        f"$s.Speak('{_esc(text)}'); $s.Dispose();"
    )
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=120)
        return r.returncode == 0 and dest.is_file() and dest.stat().st_size > 44
    except (OSError, subprocess.TimeoutExpired):
        return False


def _pyttsx3(text: str, dest: Path, rate: int) -> bool:
    try:
        import pyttsx3
    except ImportError:
        return False
    with _PYTTSX3_LOCK:  # one pyttsx3 engine per process; lines may be spoken from worker threads
        return _pyttsx3_locked(pyttsx3, text, dest, rate)


def _pyttsx3_locked(pyttsx3: Any, text: str, dest: Path, rate: int) -> bool:
    engine = pyttsx3.init()
    engine.setProperty("rate", 175 + rate * 20)
    engine.save_to_file(text, str(dest))
    engine.runAndWait()
    return dest.is_file() and dest.stat().st_size > 44


def _resample(src: Path, dest: Path) -> None:
    ff = ffmpeg_bin()
    if not ff:
        write_silence(dest, 0.5) if not src.exists() else src.replace(dest)
        return
    subprocess.run([ff, "-y", "-i", str(src), "-ar", "24000", "-ac", "1", str(dest)], check=True, capture_output=True)


def _esc(s: str) -> str:
    return s.replace("'", "''")
