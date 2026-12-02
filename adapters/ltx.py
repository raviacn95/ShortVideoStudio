from __future__ import annotations

from typing import TYPE_CHECKING, Any

from studio.pipeline import FatalStageError
from studio.visuals.bundle import export_bundle, write_manifest

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage


class LtxRemote:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        root = export_bundle(job, ctx, model="ltx")
        scenes = __import__("json").loads((root / "scenes.json").read_text(encoding="utf-8"))
        pending = [{**s, "file": f"{int(s['id']):02d}.mp4", "source": "pending_remote"} for s in scenes]
        write_manifest(job, pending, provider="ltx", status="pending_remote")
        raise FatalStageError(
            f"ltx is remote-only. Weights license=review (check before commercial). Bundle: {root.as_posix()}. "
            f"Import after Colab: studio visuals import --job {job.id} --from <clips_dir>"
        )
