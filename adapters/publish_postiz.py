from __future__ import annotations

from typing import TYPE_CHECKING, Any

from studio.pipeline import FatalStageError

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage


class PostizPublish:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        raise FatalStageError("postiz: stub only")
