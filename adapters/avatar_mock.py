from __future__ import annotations

from typing import TYPE_CHECKING, Any

from studio.avatar.bundle import roles_for, target_beats, write_meta
from studio.ffmpeg import run

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage


class MockAvatar:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        scenes = []
        clips = job.dir / "clips"
        clips.mkdir(parents=True, exist_ok=True)
        for i, beat in enumerate(target_beats(job, roles_for(ctx, job))):
            sid = int(beat.get("id", i))
            name = f"avatar_{sid:02d}.mp4"
            dest = clips / name
            dur = float(beat["duration"])
            run(["-f", "lavfi", "-i", f"color=c=0x335577:s=360x640:d={dur:.3f}:r=8", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", str(dest)])
            scenes.append({"id": sid, "role": beat.get("role"), "file": name, "source": "mock", "duration": dur})
        write_meta(job, {"adapter": "mock", "ai_generated": True, "consent_hash": None, "profile": job.params.get("profile"), "scenes": scenes, "disclosure": "AI-generated"})
        return {"meta": "clips/avatar_meta.json"}
