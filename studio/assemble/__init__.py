from __future__ import annotations

from pathlib import Path

from studio.assemble.caption import ai_caption_line
from studio.jobs import Job
from studio.pipeline import Stage as BaseStage

__all__ = ["Stage", "ai_caption_line"]


class Stage(BaseStage):
    name = "assemble"

    def outputs(self, job: Job) -> list[Path]:
        return [
            job.dir / "final.mp4",
            job.dir / "cover.jpg",
            job.dir / "caption.txt",
            job.dir / "assemble_meta.json",
        ]
