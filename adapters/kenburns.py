from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from studio.visuals.bundle import load_script, render_size, scene_hash, write_manifest
from studio.visuals.credits import row, write
from studio.visuals.stills import kenburns, make_still

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage


class KenBurns:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        script = load_script(job)
        palette = list(ctx.cfg.brand.get("palette") or ["#0F0F14", "#FF3D7F"])
        w, h, fps = render_size(ctx)
        clips = job.dir / "clips"
        stills = clips / "stills"
        scenes = []
        credits = []
        quality = "draft" if ctx.dry_run or ctx.quality != "final" else "final"
        for beat in script.get("beats") or []:
            sid = int(beat.get("id", 0))
            still = stills / f"{sid:02d}.png"
            dest = clips / f"{sid:02d}.mp4"
            color = palette[sid % len(palette)]
            accent = palette[(sid + 2) % len(palette)]
            make_still(still, w, h, color, accent)
            zoom = 1.18 if beat.get("role") == "hook" else 1.10
            kenburns(still, dest, float(beat["duration"]), w, h, fps, zoom, quality)
            look = (script.get("bible") or {}).get("look") or {}
            prompt = str(beat.get("visual_prompt") or "")
            seed = int(look.get("seed", 0))
            scenes.append({
                "id": sid,
                "file": dest.name,
                "role": beat.get("role"),
                "duration": float(beat["duration"]),
                "seed": seed,
                "prompt_hash": scene_hash(prompt, str(beat.get("negative_prompt") or ""), seed),
                "source": "kenburns",
                "license": "original",
                "remote": beat.get("role") in (self.options.get("remote_roles") or ["hook"]),
            })
            credits.append(row(sid, prompt or str(beat.get("line") or ""), "kenburns", "original"))
        write(clips / "credits.json", credits)
        write_manifest(job, scenes, provider="kenburns", status="done")
        return {"manifest": "clips/manifest.json", "credits": "clips/credits.json"}
