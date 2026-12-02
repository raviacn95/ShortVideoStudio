from __future__ import annotations

from typing import TYPE_CHECKING, Any

from studio.publish.graph import GraphClient
from studio.publish.limits import load_publish
from studio.publish.run import execute

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage


class GraphPublish:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        client = GraphClient(load_publish(ctx.cfg), ctx.cfg.home / ".env")
        return execute(job, ctx, client)
