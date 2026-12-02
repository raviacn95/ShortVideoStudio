from __future__ import annotations

import os
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING, Any

from studio.pipeline import FatalStageError
from studio.visuals.bundle import load_script, render_size, scene_hash, write_manifest
from studio.visuals.credits import row, write
from studio.visuals.frame import fit_clip, living_clip, story_plate
from studio.visuals.motion import motion_for
from studio.visuals.freestock import save_still
from studio.visuals.stockvideo import clip_query, matches_object, motion_energy, search_clips

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage

# Shared free path from gyoridavid/short-video-maker and harry0703/MoneyPrinterTurbo.
# Their servers are not started. Voice stays OpenVoice. Posting stays Stage 8.


class StockFootage:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        key = os.environ.get("PEXELS_API_KEY", "").strip()
        pixabay = os.environ.get("PIXABAY_API_KEY", "").strip()
        if not key and not pixabay:
            raise FatalStageError(
                "stock stopped: PEXELS_API_KEY is missing. "
                "short-video-maker and MoneyPrinterTurbo need that free key for footage. Not called."
            )
        if ctx.dry_run:
            raise FatalStageError("stock stopped: dry-run does not search Pexels or Pixabay. Not called.")
        script = load_script(job)
        beats = script.get("beats") or []
        if not beats:
            raise FatalStageError("stock: script has no beats")
        w, h, fps = render_size(ctx)
        clips = job.dir / "clips"
        clips.mkdir(parents=True, exist_ok=True)
        scenes = []
        credits = []
        used: set[str] = set()
        first: dict[str, Any] | None = None
        quality = "draft" if ctx.dry_run or ctx.quality != "final" else "final"
        for beat in beats:
            sid = int(beat.get("id", 0))
            dest = clips / f"{sid:02d}.mp4"
            query = clip_query(beat if isinstance(beat, dict) else {})
            if beat.get("loop") and first and sid != int(first["id"]):
                fit_clip(Path(str(first["file"])), dest, float(beat["duration"]), w, h, fps, quality)
                credits.append(row(sid, query, str(first["source"]), str(first["license"]), str(first["creator"]), str(first["page"])))
                scenes.append(_scene(sid, dest, beat, script, str(first["source"]), str(first["license"]), query, str(first["page"]), str(first["title"])))
                continue
            queries = [query]
            for extra in beat.get("queries") or []:
                text = " ".join(str(extra).split())
                if text and text not in queries:
                    queries.append(text)
            chosen = _download(queries, clips / f"{sid:02d}.src.mp4", used)
            page = ""
            title = ""
            if chosen is None:
                still = clips / "stills" / f"{sid:02d}.jpg"
                fitted = clips / "stills" / f"{sid:02d}.fit.jpg"
                try:
                    hit = save_still(query, still, key)
                except OSError as exc:
                    raise FatalStageError(f"stock: no free video or image for {query!r}") from exc
                story_plate(still, fitted, w, h)
                living_clip(still, dest, float(beat["duration"]), w, h, fps, quality, motion=motion_for(beat, self.options))
                source, license_name = hit.source, hit.license
                page, title = hit.page, hit.title
                credits.append(row(sid, query, source, license_name, hit.creator, hit.page))
            else:
                src = clips / f"{sid:02d}.src.mp4"
                fit_clip(src, dest, float(beat["duration"]), w, h, fps, quality)
                src.unlink(missing_ok=True)
                source, license_name = chosen.source, chosen.license
                page, title = chosen.page, chosen.title
                credits.append(row(sid, query, source, license_name, chosen.creator, chosen.page))
                used.add(chosen.url)
            if first is None:
                first = {
                    "id": sid,
                    "file": str(dest),
                    "source": source,
                    "license": license_name,
                    "creator": credits[-1].get("creator", ""),
                    "page": page,
                    "title": title,
                }
            scenes.append(_scene(sid, dest, beat, script, source, license_name, query, page, title))
        write(clips / "credits.json", credits)
        write_manifest(job, scenes, provider="stock", status="done")
        return {"manifest": "clips/manifest.json", "credits": "clips/credits.json"}


def _scene(sid: int, dest: Path, beat: dict[str, Any], script: dict[str, Any], source: str, license_name: str, query: str, page: str, title: str) -> dict[str, Any]:
    look = (script.get("bible") or {}).get("look") or {}
    prompt = str(beat.get("visual_prompt") or "")
    seed = int(look.get("seed", 0))
    return {
        "id": sid,
        "file": dest.name,
        "role": beat.get("role"),
        "duration": float(beat["duration"]),
        "seed": seed,
        "prompt_hash": scene_hash(prompt, str(beat.get("negative_prompt") or ""), seed),
        "source": source,
        "license": license_name,
        "query": query,
        "page": page,
        "object_ok": matches_object(title, query),
        "shot_type": beat.get("shot_type"),
        "tension": beat.get("tension"),
        "loop": bool(beat.get("loop")),
        "sync": {"caption_onset_ms": 90, "youtube_lufs": -14, "instagram_lufs": -16},
    }


def _download(queries: list[str], dest: Path, used: set[str]):
    cands = []
    for query in queries:
        for clip in search_clips(query):
            if clip.url in used or any(item.url == clip.url for item in cands):
                continue
            cands.append(clip)
        if len(cands) >= 6:
            break
    best = None
    best_key: tuple[bool, float] | None = None
    trial = dest.with_suffix(".trial.mp4")
    kept = dest.with_suffix(".best.mp4")
    dest.parent.mkdir(parents=True, exist_ok=True)
    for clip in cands[:4]:
        try:
            urllib.request.urlretrieve(clip.url, trial)
        except OSError:
            continue
        motion = motion_energy(trial)
        key = (0.6 <= motion <= 14.0, motion)
        if best_key is None or key > best_key:
            best_key = key
            best = clip
            if kept.is_file():
                kept.unlink()
            trial.replace(kept)
        else:
            trial.unlink(missing_ok=True)
    trial.unlink(missing_ok=True)
    if best is None or not kept.is_file():
        kept.unlink(missing_ok=True)
        return None
    kept.replace(dest)
    return best

