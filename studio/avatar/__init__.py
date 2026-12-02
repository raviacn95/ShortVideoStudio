from __future__ import annotations

from pathlib import Path

from studio.jobs import Job
from studio.pipeline import FatalStageError, Stage as BaseStage
from studio.voice.consent import ConsentError


class Stage(BaseStage):
    name = "avatar"
    quality_sensitive = False

    def outputs(self, job: Job) -> list[Path]:
        return [job.dir / "clips" / "avatar_meta.json"]

    def run(self, job: Job, ctx):
        try:
            return super().run(job, ctx)
        except ConsentError as exc:
            raise FatalStageError(str(exc)) from exc
