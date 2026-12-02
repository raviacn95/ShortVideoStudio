from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage


class Placeholder:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        if not ctx.dry_run:
            raise NotImplementedError(f"{stage.name}: no real provider configured in pipeline.yaml")
        artifacts: dict[str, str] = {}
        for path in stage.outputs(job):
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.suffix == ".json":
                stub = {"placeholder": True, "stage": stage.name, "job_id": job.id}
                path.write_text(json.dumps(stub), encoding="utf-8")
            else:
                path.write_bytes(b"DRYRUN")
            artifacts[path.stem] = path.relative_to(job.dir).as_posix()
        return artifacts
