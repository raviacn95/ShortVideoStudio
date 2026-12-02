from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING, Any

from studio.ffmpeg import run
from studio.pipeline import FatalStageError
from studio.visuals.bundle import load_script, render_size, scene_hash, write_manifest

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage

# Seedance 2.5 text-to-video. Higgsfield's current high-quality model.
# https://docs.higgsfield.ai/docs/models/seedance-2-5/text-to-video
HOST = "https://api.higgsfield.ai"
GENERATE = "/bytedance/seedance-2.5/text-to-video"
_BLOCKED = {"image", "images", "image_url", "audio", "audios", "video", "videos", "mask", "face"}


class HiggsfieldVideo:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        _refuse(self.options)
        key_id, secret = _keys()
        if not key_id or not secret:
            raise FatalStageError(
                "higgsfield stopped: HIGGSFIELD_API_KEY_ID and HIGGSFIELD_API_KEY_SECRET are missing. "
                f"Next call is POST {HOST}{GENERATE}. Not called."
            )
        script = load_script(job)
        beats = script.get("beats") or []
        if not beats:
            raise FatalStageError("higgsfield: script has no beats")
        for beat in beats:
            if isinstance(beat, dict):
                _refuse(beat)
        resolution = "1080p" if ctx.quality == "final" else "720p"
        out_w, out_h, fps = render_size(ctx)
        clips = job.dir / "clips"
        clips.mkdir(parents=True, exist_ok=True)
        scenes = []
        for beat in beats:
            sid = int(beat.get("id", 0))
            dest = clips / f"{sid:02d}.mp4"
            prompt = str(beat.get("visual_prompt") or beat.get("line") or "")[:2000]
            if not dest.is_file():
                src = _generate(key_id, secret, prompt, resolution, clips / f"{sid:02d}.src.mp4")
                _fit(src, dest, float(beat["duration"]), out_w, out_h, fps)
                src.unlink(missing_ok=True)
            look = (script.get("bible") or {}).get("look") or {}
            seed = int(look.get("seed", 0))
            scenes.append({
                "id": sid,
                "file": dest.name,
                "role": beat.get("role"),
                "duration": float(beat["duration"]),
                "seed": seed,
                "prompt_hash": scene_hash(prompt, str(beat.get("negative_prompt") or ""), seed),
                "source": "higgsfield",
                "model": "seedance-2.5",
            })
        write_manifest(job, scenes, provider="higgsfield", status="done")
        return {"manifest": "clips/manifest.json"}


def _keys() -> tuple[str, str]:
    key_id = os.environ.get("HIGGSFIELD_API_KEY_ID", "").strip()
    secret = os.environ.get("HIGGSFIELD_API_KEY_SECRET", "").strip()
    return key_id, secret


def _refuse(payload: dict[str, Any]) -> None:
    for key, value in payload.items():
        if key in _BLOCKED and value not in (None, "", [], {}):
            raise FatalStageError("higgsfield refuses image, audio, and face uploads")


def _generate(key_id: str, secret: str, prompt: str, resolution: str, dest: Path) -> Path:
    body = {
        "prompt": prompt,
        "aspect_ratio": "9:16",
        "duration": 4,
        "resolution": resolution,
        "bitrate_mode": "high",
        "generate_audio": False,
        "output_format": "mp4",
    }
    created = _request("POST", GENERATE, key_id, secret, body)
    request_id = str(created.get("request_id") or "")
    if not request_id:
        raise FatalStageError("higgsfield: generate returned no request_id")
    video = _poll(key_id, secret, request_id)
    dest.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(video, dest)
    return dest


def _poll(key_id: str, secret: str, request_id: str) -> str:
    path = f"/requests/{request_id}/status"
    for _ in range(36):
        time.sleep(5)
        data = _request("GET", path, key_id, secret, None)
        status = str(data.get("status") or "")
        if status == "completed":
            video = (data.get("video") or {}).get("url")
            if not video:
                raise FatalStageError("higgsfield: completed request had no video url")
            return str(video)
        if status in {"failed", "nsfw", "canceled"}:
            raise FatalStageError(f"higgsfield: {status}")
    raise FatalStageError("higgsfield: generation timed out")


def _request(method: str, path: str, key_id: str, secret: str, body: dict[str, Any] | None) -> dict[str, Any]:
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(HOST + path, data=data, method=method)
    req.add_header("Authorization", f"Key {key_id}:{secret}")
    req.add_header("Accept", "application/json")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        raise FatalStageError(f"higgsfield: HTTP {exc.code} {_safe(detail, secret)}") from exc


def _safe(text: str, secret: str) -> str:
    if secret:
        text = text.replace(secret, "[redacted]")
    return text


def _fit(src: Path, dest: Path, seconds: float, w: int, h: int, fps: int) -> None:
    run([
        "-i", str(src),
        "-t", f"{seconds:.3f}",
        "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps}",
        "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
        str(dest),
    ])
