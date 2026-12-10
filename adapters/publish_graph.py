from __future__ import annotations

from typing import TYPE_CHECKING, Any

from studio.pipeline import FatalStageError
from studio.publish.facebook import awaiting_page, page_id, post_to_page, wants_page
from studio.publish.gates import assert_inputs
from studio.publish.graph import GraphClient
from studio.publish.limits import load_publish
from studio.publish.run import _read, execute
from studio.qa.approve import assert_publishable

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage


class GraphPublish:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        if not ctx.dry_run and not job.params.get("allow_live"):
            raise FatalStageError("publish refused: this posts publicly; add --allow-live once you have approved it")
        limits = load_publish(ctx.cfg)
        client = GraphClient(limits, ctx.cfg.home / ".env")
        page = wants_page(limits) and not ctx.dry_run
        if page:
            page_id()  # fail before anything is posted anywhere
            if awaiting_page(job):
                assert_inputs(job)
                assert_publishable(job)
                post_to_page(job, limits, client)
                return {"publish": "publish.json"}
        outputs = execute(job, ctx, client)
        if page and _read(job).get("status") == "published":
            post_to_page(job, limits, client)
        return outputs
