from __future__ import annotations

from typing import TYPE_CHECKING, Any

from studio.pipeline import FatalStageError
from studio.visuals.bundle import export_bundle, write_manifest

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage


class WanRemote:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        root = export_bundle(job, ctx, model="wan")
        scenes = __import__("json").loads((root / "scenes.json").read_text(encoding="utf-8"))
        pending = [{**s, "file": f"{int(s['id']):02d}.mp4", "source": "pending_remote"} for s in scenes]
        write_manifest(job, pending, provider="wan", status="pending_remote")
        raise FatalStageError(
            "wan is remote-only (no local GPU, torch forbidden). "
            "Weights: huggingface.co/Wan-AI/Wan2.1-T2V-1.3B (Apache-2.0). "
            f"Bundle at {root.as_posix()}. "
            "Upload to Colab/Kaggle (runner/colab_runner.ipynb) then: studio visuals import --job "
            f"{job.id} --from <clips_dir>"
        )
