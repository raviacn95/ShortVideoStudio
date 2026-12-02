from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from studio.jobs import Job
from studio.pipeline import FatalStageError, RunContext

WAN_PIN = "9737cba9c1c3c4d04b33fcad41c111989865d315"
LTX_PIN = "4b2d053057623ddd4d0a1d3e9cd28890e9ef487f"
WAN_MODEL = "T2V-1.3B"
WAN_HF = "Wan-AI/Wan2.1-T2V-1.3B"


def scene_hash(prompt: str, negative: str, seed: int) -> str:
    return hashlib.sha256(f"{prompt}\n{negative}\n{seed}".encode()).hexdigest()[:16]


def load_script(job: Job) -> dict[str, Any]:
    path = job.dir / "script.json"
    if not path.is_file():
        raise FatalStageError("visuals: script.json missing; run story first")
    return json.loads(path.read_text(encoding="utf-8"))


def render_size(ctx: RunContext) -> tuple[int, int, int]:
    if ctx.dry_run:
        return 360, 640, 8
    block = (ctx.cfg.pipeline.get("render") or {}).get(ctx.quality) or {}
    return int(block.get("width", 540)), int(block.get("height", 960)), int(block.get("fps", 30))


def remote_beats(script: dict[str, Any], roles: list[str]) -> list[dict[str, Any]]:
    beats = script.get("beats") or []
    picked = [b for b in beats if str(b.get("role")) in roles]
    return picked or beats[:1]


def export_bundle(job: Job, ctx: RunContext, *, model: str = "wan", roles: list[str] | None = None) -> Path:
    if ctx.quality == "final" and ctx.cfg.require_approval_for_final and not job.params.get("approved"):
        raise FatalStageError("visuals: approve draft before remote final render")
    script = load_script(job)
    look = ((script.get("bible") or {}).get("look") or ctx.cfg.series_cfg(job.series)["bible"]["look"])
    seed = int(look.get("seed", 0))
    w, h, fps = render_size(ctx)
    if ctx.quality != "draft" and not job.params.get("approved"):
        w, h, fps = int(ctx.cfg.pipeline["render"]["draft"]["width"]), int(ctx.cfg.pipeline["render"]["draft"]["height"]), int(ctx.cfg.pipeline["render"]["draft"]["fps"])
    roles = roles or list(ctx.stage_cfg.options.get("remote_roles") or ["hook"])
    scenes = []
    for beat in remote_beats(script, roles):
        prompt = str(beat.get("visual_prompt") or "")
        negative = str(beat.get("negative_prompt") or look.get("negative_prompt") or "")
        scenes.append({
            "id": beat.get("id", 0),
            "role": beat.get("role"),
            "prompt": prompt,
            "negative": negative,
            "seed": seed,
            "prompt_hash": scene_hash(prompt, negative, seed),
            "duration": float(beat["duration"]),
            "width": w,
            "height": h,
            "fps": fps,
        })
    root = job.dir / "remote" / "bundle"
    root.mkdir(parents=True, exist_ok=True)
    meta = {
        "job_id": job.id,
        "quality": "draft" if not job.params.get("approved") else ctx.quality,
        "approved": bool(job.params.get("approved")),
        "model": model,
        "wan_pin": WAN_PIN,
        "wan_variant": WAN_MODEL,
        "hf_repo": WAN_HF,
        "ltx_pin": LTX_PIN,
        "offload": True,
        "target": "t4-16gb",
        "scenes": scenes,
    }
    (root / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    (root / "script.json").write_text(json.dumps(script, indent=2), encoding="utf-8")
    (root / "scenes.json").write_text(json.dumps(scenes, indent=2), encoding="utf-8")
    ctx.log.info("bundle_exported", extra={"job_id": job.id, "scenes": len(scenes), "dir": str(root)})
    return root


def write_manifest(job: Job, scenes: list[dict[str, Any]], *, provider: str, status: str) -> Path:
    path = job.dir / "clips" / "manifest.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"provider": provider, "status": status, "scenes": scenes}, indent=2), encoding="utf-8")
    return path


def import_bundle(job: Job, src: Path, ctx: RunContext | None = None) -> dict[str, str]:
    src = src.resolve()
    incoming = src / "manifest.json"
    if not incoming.is_file():
        raise FatalStageError(f"visuals import: missing {incoming}")
    data = json.loads(incoming.read_text(encoding="utf-8"))
    exported = job.dir / "remote" / "bundle" / "scenes.json"
    expected = {int(s["id"]): s for s in json.loads(exported.read_text(encoding="utf-8"))} if exported.is_file() else {}
    clips_dir = job.dir / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    scenes: list[dict[str, Any]] = []
    for item in data.get("scenes") or []:
        sid = int(item["id"])
        exp = expected.get(sid)
        if exp and item.get("prompt_hash") != exp["prompt_hash"]:
            raise FatalStageError(f"visuals import: prompt hash mismatch for scene {sid}")
        if exp and int(item.get("seed", -1)) != int(exp["seed"]):
            raise FatalStageError(f"visuals import: seed mismatch for scene {sid}")
        src_file = src / str(item.get("file") or f"{sid:02d}.mp4")
        if not src_file.is_file() or src_file.stat().st_size == 0:
            raise FatalStageError(f"visuals import: missing clip {src_file.name}")
        dest = clips_dir / f"{sid:02d}.mp4"
        dest.write_bytes(src_file.read_bytes())
        scenes.append({
            "id": sid,
            "file": dest.name,
            "seed": item.get("seed"),
            "prompt_hash": item.get("prompt_hash"),
            "duration": item.get("duration"),
            "source": "remote",
        })
    write_manifest(job, scenes, provider=str(data.get("provider") or "wan"), status="imported")
    return {"manifest": "clips/manifest.json"}
