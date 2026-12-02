from __future__ import annotations

import importlib.util
import time
from typing import TYPE_CHECKING, Any

from studio.pipeline import FatalStageError
from studio.voice.consent import ConsentError, require_clone
from studio.voice.profile import prepare_profile

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage

OPENVOICE_REPO = "myshell-ai/OpenVoice"
OPENVOICE_PIN = "74a1d147b17a8c3092dd5430504bd83ef6c7eb23"
CPU_SMOKE = "torch missing; openvoice missing; no consents/*.json; no voice/profiles/*; CPU clone not run. remote-only."


def cpu_smoke() -> tuple[bool, float, str]:
    started = time.perf_counter()
    missing = [name for name in ("torch", "openvoice") if importlib.util.find_spec(name) is None]
    if missing:
        return False, time.perf_counter() - started, f"ModuleNotFoundError: No module named '{missing[0]}'"
    return True, time.perf_counter() - started, "imports_ok"


class CloneTTS:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        from studio.voice.bundle import export_voice, import_voice

        profile = str(job.params.get("profile") or "host")
        try:
            require_clone(ctx.cfg, profile)
            prepare_profile(ctx.cfg, profile)
        except ConsentError as exc:
            raise FatalStageError(str(exc)) from exc
        export_voice(job, ctx.cfg, profile)
        out = job.dir / "remote" / "voice_out"
        if (out / "00.wav").is_file():
            import_voice(job, out, ctx.cfg)
            return {"voice": "audio/voice.wav", "words": "audio/voice_words.json", "meta": "audio/voice_meta.json"}
        raise FatalStageError(
            f"tts_clone is remote-only. OpenVoice pin {OPENVOICE_PIN}. "
            f"Bundle is {job.dir.as_posix()}/remote/voice. Put 00.wav... in remote/voice_out and rerun."
        )
