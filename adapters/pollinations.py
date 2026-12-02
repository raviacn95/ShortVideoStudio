from __future__ import annotations

import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING, Any

from studio.ffmpeg import run
from studio.pipeline import FatalStageError
from studio.visuals.bundle import load_script, render_size, scene_hash, write_manifest
from studio.visuals.frame import living_clip
from studio.visuals.motion import motion_for
from studio.visuals.prop import stamp_gag

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage

# Classic Pollinations stills. Video at gen.pollinations.ai needs a paid key.
HOST = "https://image.pollinations.ai"
LOCK = (
    "exactly one boy alone, seen from behind, short straight brown hair, "
    "olive green hoodie, brown shorts, white socks, one tiny red diamond kite"
)


class PollinationsVideo:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        script = load_script(job)
        beats = script.get("beats") or []
        if not beats:
            raise FatalStageError("pollinations: script has no beats")
        out_w, out_h, fps = render_size(ctx) if ctx.dry_run else (1080, 1920, 30)
        clips = job.dir / "clips"
        stills = clips / "stills"
        stills.mkdir(parents=True, exist_ok=True)
        look = (script.get("bible") or {}).get("look") or {}
        seed = int(look.get("seed", 21))
        quality = "draft" if ctx.dry_run or ctx.quality != "final" else "final"
        scenes = []
        for index, beat in enumerate(beats):
            sid = int(beat["id"]) if beat.get("id") is not None else index
            still = stills / f"{sid:02d}.jpg"
            dest = clips / f"{sid:02d}.mp4"
            prompt = _prompt(beat, script)
            if not dest.is_file():
                if not still.is_file():
                    _fetch(prompt, seed, still)
                living_clip(stamp_gag(still, prompt, sid), dest, float(beat["duration"]), out_w, out_h, fps, quality, motion=motion_for(beat, self.options))
            scenes.append({
                "id": sid,
                "file": dest.name,
                "role": beat.get("role"),
                "duration": float(beat["duration"]),
                "seed": seed,
                "prompt_hash": scene_hash(prompt, str(beat.get("negative_prompt") or ""), seed),
                "source": "pollinations",
                "model": "flux",
            })
        write_manifest(job, scenes, provider="pollinations", status="done")
        return {"manifest": "clips/manifest.json"}


def _prompt(beat: dict[str, Any], script: dict[str, Any]) -> str:
    lock = str(((script.get("bible") or {}).get("character") or LOCK)).strip()
    raw = str(beat.get("visual_prompt") or beat.get("line") or "")
    for token in ("paper-cutout", "paper cutout", "layered paper", "paper "):
        raw = raw.replace(token, "")
    return (
        f"Photoreal photograph, 9:16, {lock}, {raw.strip(' ,')}. "
        "Soft natural light, subject clearly visible, no cartoon, no illustration, no watermark, no extra person."
    )[:500]


def _fetch(prompt: str, seed: int, dest: Path) -> None:
    query = urllib.parse.urlencode({
        "width": "768",
        "height": "1344",
        "nologo": "true",
        "model": "flux",
        "seed": str(seed),
    })
    url = f"{HOST}/{urllib.parse.quote(prompt)}?{query}"
    raw = Path(str(dest) + ".raw.jpg")
    last = ""
    for attempt in range(8):
        req = urllib.request.Request(url)
        req.add_header("User-Agent", "ShortVideoStudio/1")
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                blob = resp.read()
            if len(blob) < 4096:
                raise FatalStageError("pollinations: empty image")
            raw.write_bytes(blob)
            dest.parent.mkdir(parents=True, exist_ok=True)
            run([
                "-i", str(raw),
                "-vf", "crop=in_w:in_h-96:0:0",
                "-q:v", "3",
                str(dest),
            ])
            raw.unlink(missing_ok=True)
            return
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            last = f"pollinations: HTTP {exc.code}"
            if exc.code not in {402, 429, 503} or attempt == 7:
                raise FatalStageError(last) from exc
            wait = 45
            hit = re.search(r"retry after (\d+)", body.lower())
            if hit:
                wait = int(hit.group(1)) + 1
            time.sleep(wait)
        except TimeoutError as exc:
            last = "pollinations: timeout"
            if attempt == 7:
                raise FatalStageError(last) from exc
            time.sleep(5)
    raise FatalStageError(last)
