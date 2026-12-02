from __future__ import annotations

from typing import TYPE_CHECKING, Any

from studio.avatar.bundle import roles_for, target_beats, write_meta

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage


class NoneAvatar:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        scenes = [
            {"id": int(b.get("id", i)), "role": b.get("role"), "source": "none"}
            for i, b in enumerate(target_beats(job, roles_for(ctx, job)))
        ]
        write_meta(job, {"adapter": "none", "ai_generated": True, "consent_hash": None, "profile": None, "scenes": scenes, "disclosure": "AI-generated"})
        return {"meta": "clips/avatar_meta.json"}
