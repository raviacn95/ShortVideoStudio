from __future__ import annotations

from typing import TYPE_CHECKING, Any

from studio.avatar.bundle import INFINITETALK_PIN, export_avatar, write_meta
from studio.avatar.gate import require_face
from studio.pipeline import FatalStageError
from studio.voice.consent import ConsentError

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage


class LipSyncRemote:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        profile = str(job.params.get("profile") or "")
        try:
            face, consent = require_face(ctx.cfg, profile)
        except ConsentError as exc:
            raise FatalStageError(str(exc)) from exc
        if ctx.quality == "final" and ctx.cfg.require_approval_for_final and not job.params.get("approved"):
            raise FatalStageError("avatar: approve draft before remote final lip-sync")
        root = export_avatar(job, ctx, adapter="lipsync_remote")
        (root / "face.path").write_text(face.as_posix(), encoding="utf-8")
        write_meta(job, {
            "adapter": "lipsync_remote",
            "status": "pending_remote",
            "ai_generated": True,
            "consent_hash": consent["signed_hash"],
            "profile": profile,
            "pin": INFINITETALK_PIN,
            "scenes": [],
            "disclosure": "AI-generated",
        })
        raise FatalStageError(
            f"lipsync_remote is remote-only (InfiniteTalk {INFINITETALK_PIN}, no local torch). "
            f"Bundle {root.as_posix()}. Run runner/colab_runner.ipynb then: "
            f"studio avatar import --job {job.id} --from <clips_dir>"
        )
