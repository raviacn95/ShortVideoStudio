from __future__ import annotations

from pathlib import Path

from studio.jobs import Job
from studio.pipeline import Stage as BaseStage


class Stage(BaseStage):
    name = "visuals"

    def outputs(self, job: Job) -> list[Path]:
        return [job.dir / "clips" / "manifest.json"]
