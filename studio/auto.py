from __future__ import annotations

import os

from studio.ai import resolve_mode
from studio.config import Config
from studio.jobs import Job, JobStore
from studio.pipeline import FatalStageError, RunOptions, Runner

# Veo, then Kling, then Higgsfield. Voice clone is the other remote step.
ORDER = ("story", "visuals", "avatar", "voice", "assemble", "qa")
OK = {"done", "skipped"}


def keyed_visuals_provider() -> str | None:
    """The first AI video provider with a key in the environment, or None."""
    if os.environ.get("GEMINI_API_KEY", "").strip():
        return "veo"
    if os.environ.get("KLING_API_KEY", "").strip():
        return "kling"
    if os.environ.get("HIGGSFIELD_API_KEY_ID", "").strip() and os.environ.get("HIGGSFIELD_API_KEY_SECRET", "").strip():
        return "higgsfield"
    return None


def visuals_provider() -> str:
    picked = keyed_visuals_provider()
    if picked is None:
        raise FatalStageError("Veo and Kling were not called. GEMINI_API_KEY and KLING_API_KEY are missing.")
    return picked


def stage_override(job: Job, mode: str, stage: str) -> str | None:
    """Provider override for one stage. off: none; on: AI required; auto: AI only where it is ready."""
    if mode == "off" or stage not in ("voice", "visuals"):
        return None
    if stage == "visuals":
        return visuals_provider() if mode == "on" else keyed_visuals_provider()
    if mode == "on" or (job.dir / "remote" / "voice_out" / "00.wav").is_file():
        return "tts_clone"
    return None


def run_auto(cfg: Config, store: JobStore, job: Job, profile: str = "host", ai_mode: str | None = None) -> list:
    store.set_params(job.id, profile=profile)
    mode = resolve_mode(cfg, ai_mode)
    runner = Runner(cfg, store)
    results = []
    for stage in ORDER:
        batch = runner.run(
            store.get(job.id),
            RunOptions(quality=job.quality, only_stage=stage, provider_override=stage_override(job, mode, stage), ai_mode=mode),
        )
        results.extend(batch)
        if any(item.status not in OK for item in batch):
            break
    return results
