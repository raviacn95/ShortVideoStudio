from __future__ import annotations

from pathlib import Path

from studio.jobs import Job
from studio.pipeline import Stage as BaseStage


class Stage(BaseStage):
    name = "publish"
    quality_sensitive = False

    def outputs(self, job: Job) -> list[Path]:
        return [job.dir / "publish.json"]
