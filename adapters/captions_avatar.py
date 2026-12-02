from __future__ import annotations

from typing import TYPE_CHECKING, Any

from studio.avatar.bundle import roles_for, target_beats, write_meta
from studio.ffmpeg import run

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage


class CaptionsAvatar:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        scenes = []
        clips = job.dir / "clips"
        clips.mkdir(parents=True, exist_ok=True)
        audio = job.dir / "audio" / "voice.wav"
        for i, beat in enumerate(target_beats(job, roles_for(ctx, job))):
            sid = int(beat.get("id", i))
            name = f"avatar_{sid:02d}.mp4"
            dest = clips / name
            dur = float(beat["duration"])
            if audio.is_file():
                run([
                    "-f", "lavfi", "-i", f"color=c=0x111827:s=540x960:d={dur:.3f}:r=30",
                    "-ss", f"{float(beat['start']):.3f}", "-t", f"{dur:.3f}", "-i", str(audio),
                    "-filter_complex", "[1:a]showwaves=s=540x180:mode=cline:colors=0xFFD400[w];[0:v][w]overlay=0:700",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", str(dest),
                ])
            else:
                run(["-f", "lavfi", "-i", f"color=c=0x111827:s=540x960:d={dur:.3f}:r=30", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", str(dest)])
            scenes.append({"id": sid, "role": beat.get("role"), "file": name, "source": "captions_avatar", "duration": dur})
        write_meta(job, {"adapter": "captions_avatar", "ai_generated": True, "consent_hash": None, "profile": None, "scenes": scenes, "disclosure": "AI-generated"})
        return {"meta": "clips/avatar_meta.json"}
