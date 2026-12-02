from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

from studio.pipeline import FatalStageError
from studio.visuals.bundle import load_script, render_size, scene_hash, write_manifest
from studio.visuals.credits import load, row, write
from studio.visuals.frame import living_clip, story_plate
from studio.voice.wavutil import duration_s
from studio.visuals.freestock import save_pinned, save_still
from studio.visuals.motion import motion_for, word_offset
from studio.visuals.route import scene_provider
from studio.visuals.stills import kenburns, make_still

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage


class FreeStock:
    """Free commercial stills (Pexels photos, else Openverse CC0/PDM) when a scene needs a picture."""

    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        import os

        script = load_script(job)
        beats = script.get("beats") or []
        if not beats:
            raise FatalStageError("freestock: script has no beats")
        key = os.environ.get("PEXELS_API_KEY", "").strip()
        w, h, fps = render_size(ctx)
        clips = job.dir / "clips"
        stills = clips / "stills"
        scenes = []
        credits = []
        look = (script.get("bible") or {}).get("look") or {}
        seed = int(look.get("seed", 0))
        quality = "draft" if ctx.dry_run or ctx.quality != "final" else "final"
        palette = list(ctx.cfg.brand.get("palette") or ["#0F0F14", "#FF3D7F"])
        prior = {int(item.get("id", -1)): item for item in load(clips / "credits.json")}
        last = len(beats) - 1
        for index, beat in enumerate(beats):
            sid = int(beat.get("id", 0))
            query = _query(beat)
            still = stills / f"{sid:02d}.jpg"
            fitted = stills / f"{sid:02d}.fit.jpg"
            dest = clips / f"{sid:02d}.mp4"
            choice = scene_provider(beat, self.options, "freestock")
            motion = motion_for(beat, self.options)
            trace = query
            if dest.is_file() and dest.stat().st_size > 32 and choice not in {"freestock", "stock", "kenburns"}:
                kept = prior.get(sid) or row(sid, query, choice, "provider-terms")
                credits.append(kept)
                source, license_name = str(kept.get("source")), str(kept.get("license"))
            elif choice == "kenburns":
                color = palette[sid % len(palette)]
                make_still(still, w, h, color, palette[(sid + 2) % len(palette)])
                source, license_name = "kenburns", "original"
                credits.append(row(sid, query, source, license_name))
                kenburns(still, dest, float(beat["duration"]), w, h, fps, 1.10, quality)
            else:
                spec = beat.get("still") if isinstance(beat.get("still"), dict) else {}
                try:
                    hit = save_pinned(spec, still) if spec.get("url") else save_still(query, still, key)
                except OSError as exc:
                    raise FatalStageError(f"freestock: no free commercial image for {query!r}: {exc}") from exc
                story_plate(still, fitted, w, h)
                source, license_name = hit.source, hit.license
                credits.append(row(sid, query, source, license_name, hit.creator, hit.page, hit.title))
                trace = f"{hit.url}|{hit.title}"
                _sync_hit(job, beats, index, motion)
                living_clip(still, dest, _spoken(job, beat, index, last), width=w, height=h, fps=fps, quality=quality, motion=motion)
            prompt = str(beat.get("visual_prompt") or "")
            scenes.append({
                "id": sid,
                "file": dest.name,
                "role": beat.get("role"),
                "duration": float(beat["duration"]),
                "seed": seed,
                "prompt_hash": scene_hash(prompt, str(beat.get("negative_prompt") or ""), seed),
                "source": source,
                "license": license_name,
                "motion": motion["name"],
                "trace_id": scene_hash(trace, motion["name"], sid),
            })
        write(clips / "credits.json", credits)
        write_manifest(job, scenes, provider="freestock", status="done")
        return {"manifest": "clips/manifest.json", "credits": "clips/credits.json"}


def _sync_hit(job: Job, beats: list[dict[str, Any]], index: int, motion: dict[str, Any]) -> None:
    needle = str(motion.get("sync") or "")
    words_path = job.dir / "audio" / "voice_words.json"
    if not needle or not words_path.is_file():
        return
    words = json.loads(words_path.read_text(encoding="utf-8")).get("words") or []
    start = 0.0
    for i, beat in enumerate(beats):
        wav = job.dir / "audio" / "beats" / f"{int(beat.get('id', i)):02d}.wav"
        dur = duration_s(wav) if wav.is_file() else float(beat["duration"])
        if i == index:
            hit = word_offset(words, start, start + dur, needle)
            if hit is not None:
                motion["hit_s"] = round(hit, 3)
            return
        start += dur + (0.0 if i == len(beats) - 1 else 0.1)


def _spoken(job: Job, beat: dict[str, Any], index: int, last: int) -> float:
    wav = job.dir / "audio" / "beats" / f"{int(beat.get('id', index)):02d}.wav"
    if wav.is_file():
        return max(0.8, duration_s(wav) + (0.0 if index == last else 0.1))
    return float(beat["duration"])


def _query(beat: dict[str, Any]) -> str:
    text = str(beat.get("visual_prompt") or beat.get("line") or "daylight")
    return " ".join(text.split()[:6]) or "daylight"
