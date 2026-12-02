from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutTimeout
from pathlib import Path
from typing import TYPE_CHECKING, Any

from studio.pipeline import FatalStageError
from studio.visuals.bundle import load_script, render_size, scene_hash, write_manifest

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage

# Experimental. Not part of the default visuals chain. Text prompts only.
SPACE = "Upsampler/wan-2-2-14b-text-to-video"
TIMEOUT_S = 90
_BLOCKED = {"image", "images", "audio", "audios", "video", "videos", "mask", "reference", "face"}


class WanHF:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        refuse_upload(self.options)
        script = load_script(job)
        beats = script.get("beats") or []
        if not beats:
            raise FatalStageError("wan_hf: script has no beats")
        for beat in beats:
            refuse_upload(beat if isinstance(beat, dict) else {})
        try:
            return _once(job, ctx, beats)
        except Exception as exc:
            reason = _safe(str(exc) or type(exc).__name__)
            ctx.log.info("wan_hf_fallback", extra={"reason": reason, "next": "stock"})
            return _fallback(job, stage, ctx, reason)


def refuse_upload(payload: dict[str, Any]) -> None:
    for key, value in payload.items():
        if key in _BLOCKED and value not in (None, "", [], {}):
            raise FatalStageError("wan_hf refuses image, audio, and consent-gated uploads")


def _once(job: Job, ctx: RunContext, beats: list[dict[str, Any]]) -> dict[str, str]:
    from studio.ffmpeg import run

    token = os.environ.get("HF_TOKEN") or os.environ.get("HUGGING_FACE_HUB_TOKEN") or None
    out_w, out_h, fps = render_size(ctx)
    clips = job.dir / "clips"
    clips.mkdir(parents=True, exist_ok=True)
    scenes = []
    for beat in beats:
        sid = int(beat.get("id", 0))
        dest = clips / f"{sid:02d}.mp4"
        prompt = str(beat.get("visual_prompt") or beat.get("line") or "")[:2000]
        src = Path(_call_space(prompt, token))
        raw = clips / f"{sid:02d}.src.mp4"
        raw.write_bytes(src.read_bytes())
        run([
            "-stream_loop", "-1", "-i", str(raw), "-t", f"{float(beat['duration']):.3f}",
            "-vf", f"scale={out_w}:{out_h}:force_original_aspect_ratio=increase,crop={out_w}:{out_h},fps={fps}",
            "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(dest),
        ])
        raw.unlink(missing_ok=True)
        look = (load_script(job).get("bible") or {}).get("look") or {}
        seed = int(look.get("seed", 0))
        scenes.append({
            "id": sid,
            "file": dest.name,
            "role": beat.get("role"),
            "duration": float(beat["duration"]),
            "seed": seed,
            "prompt_hash": scene_hash(prompt, str(beat.get("negative_prompt") or ""), seed),
            "source": "wan_hf",
        })
    write_manifest(job, scenes, provider="wan_hf", status="done")
    return {"manifest": "clips/manifest.json"}


def _call_space(prompt: str, token: str | None) -> str:
    from gradio_client import Client

    client = Client(SPACE, token=token)
    pool = ThreadPoolExecutor(max_workers=1)
    try:
        fut = pool.submit(
            client.predict,
            prompt,
            "9:16 (480x832)",
            4,
            "text, watermark, logo, distorted hands, low quality",
            2,
            1,
            1,
            0,
            False,
            api_name="/generate_video",
        )
        result = fut.result(timeout=TIMEOUT_S)
    except FutTimeout as exc:
        raise TimeoutError("wan_hf timeout 90s") from exc
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    return _video_path(result)


def _video_path(result: Any) -> str:
    payload = result[0] if isinstance(result, (list, tuple)) else result
    if isinstance(payload, dict):
        payload = payload.get("video") or payload.get("path")
    path = str(payload or "")
    if not path or not Path(path).is_file():
        raise FatalStageError("wan_hf returned no video file")
    return path


def _fallback(job: Job, stage: Stage, ctx: RunContext, reason: str) -> dict[str, str]:
    from adapters.kenburns import KenBurns
    from adapters.stock_footage import StockFootage

    if os.environ.get("PEXELS_API_KEY", "").strip():
        try:
            return StockFootage().run(job, stage, ctx)
        except Exception as exc:
            ctx.log.info("wan_hf_fallback", extra={"reason": _safe(str(exc)), "next": "kenburns"})
    else:
        ctx.log.info("wan_hf_fallback", extra={"reason": "PEXELS_API_KEY missing", "next": "kenburns"})
    ctx.log.info("wan_hf_fallback", extra={"reason": reason, "next": "kenburns"})
    return KenBurns().run(job, stage, ctx)


def _safe(reason: str) -> str:
    secret = os.environ.get("HF_TOKEN") or os.environ.get("HUGGING_FACE_HUB_TOKEN") or ""
    if secret:
        reason = reason.replace(secret, "[redacted]")
    return reason[:300]
