from __future__ import annotations

from typing import TYPE_CHECKING, Any

from studio.publish.mockclient import holder
from studio.publish.run import execute

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage


class MockPublish:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        return execute(job, ctx, holder.client)
