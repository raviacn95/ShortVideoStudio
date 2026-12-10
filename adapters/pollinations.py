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
KEY_ENV = "POLLINATIONS_API_KEY"  # free account key from enter.pollinations.ai: lifts the 1-image-per-45-s limit
FREE_GAP_S = 45                   # anonymous limit: one image every 45 s per IP
KEYED_HOST = "https://gen.pollinations.ai"
KEYED_MODEL = "black-forest-labs/flux.1-schnell"  # $0.002 per image; the key spends free Quest credit only
_KEY_REFUSED = False              # set once the key runs out of credit: the rest of the run uses the free tier


def api_key() -> str:
    """The user's Pollinations key (environment or setx-saved), or "" (anonymous, rate limited)."""
    from studio import userenv

    return userenv.get(KEY_ENV)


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
    fetch_still(prompt, seed, dest)


def _request(prompt: str, seed: int, keyed: bool) -> urllib.request.Request:
    """Keyed: the billed gen.pollinations.ai API (no 45 s limit). Anonymous: the free legacy host."""
    size = {"width": "768", "height": "1344", "seed": str(seed)}
    if keyed:
        query = urllib.parse.urlencode({**size, "model": KEYED_MODEL})
        req = urllib.request.Request(f"{KEYED_HOST}/image/{urllib.parse.quote(prompt)}?{query}")
        req.add_header("Authorization", f"Bearer {api_key()}")
    else:
        query = urllib.parse.urlencode({**size, "nologo": "true", "model": "flux"})
        req = urllib.request.Request(f"{HOST}/{urllib.parse.quote(prompt)}?{query}")
    req.add_header("User-Agent", "ShortVideoStudio/1")
    return req


def fetch_still(prompt: str, seed: int, dest: Path, attempts: int = 8) -> None:
    global _KEY_REFUSED
    raw = Path(str(dest) + ".raw.jpg")
    last = ""
    for attempt in range(attempts):
        keyed = bool(api_key()) and not _KEY_REFUSED
        try:
            with urllib.request.urlopen(_request(prompt, seed, keyed), timeout=90) as resp:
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
            if keyed and exc.code in {401, 402, 403}:  # key out of credit or budget: carry on on the free tier
                _KEY_REFUSED = True
                continue
            if exc.code not in {402, 429, 503} or attempt == attempts - 1:
                raise FatalStageError(last) from exc
            wait = FREE_GAP_S if attempts > 3 else 15
            hit = re.search(r"retry after (\d+)", body.lower())
            if hit:
                wait = int(hit.group(1)) + 1
            time.sleep(wait)
        except TimeoutError as exc:
            last = "pollinations: timeout"
            if attempt == attempts - 1:
                raise FatalStageError(last) from exc
            time.sleep(5)
    raise FatalStageError(last)
