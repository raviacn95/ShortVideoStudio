from __future__ import annotations

import os

from studio.config import Config
from studio.jobs import Job, JobStore
from studio.pipeline import FatalStageError, RunOptions, Runner

# Veo, then Kling, then Higgsfield. Voice clone is the other remote step.
ORDER = ("story", "visuals", "avatar", "voice", "assemble", "qa")
OK = {"done", "skipped"}


def visuals_provider() -> str:
    if os.environ.get("GEMINI_API_KEY", "").strip():
        return "veo"
    if os.environ.get("KLING_API_KEY", "").strip():
        return "kling"
    if os.environ.get("HIGGSFIELD_API_KEY_ID", "").strip() and os.environ.get("HIGGSFIELD_API_KEY_SECRET", "").strip():
        return "higgsfield"
    raise FatalStageError("Veo and Kling were not called. GEMINI_API_KEY and KLING_API_KEY are missing.")


def run_auto(cfg: Config, store: JobStore, job: Job, profile: str = "host") -> list:
    store.set_params(job.id, profile=profile)
    runner = Runner(cfg, store)
    results = []
    for stage in ORDER:
        override = {"voice": "tts_clone"}.get(stage)
        if stage == "visuals":
            override = visuals_provider()
        batch = runner.run(
            store.get(job.id),
            RunOptions(quality=job.quality, only_stage=stage, provider_override=override),
        )
        results.extend(batch)
        if any(item.status not in OK for item in batch):
            break
    return results
