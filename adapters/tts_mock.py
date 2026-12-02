from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from studio.voice.engine import run_tts
from studio.voice.wavutil import write_silence

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage


class MockTTS:
    calls = 0

    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        profile = str(job.params.get("profile") or "mock")

        def speak(text: str, dest: Path, duration: float, **_kwargs: Any) -> None:
            MockTTS.calls += 1
            write_silence(dest, duration)

        return run_tts(job, ctx, speak=speak, provider="mock", profile=profile, consent_hash=None)
