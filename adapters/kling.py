from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING, Any

from studio.ffmpeg import run
from studio.pipeline import FatalStageError
from studio.visuals.bundle import load_script, render_size, scene_hash, write_manifest
from studio.visuals.route import quota_exhausted

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage

# Kling 2.6 text-to-video. Official API, watermark off.
# https://kling.ai/document-api/api/video/2-6/text-to-video
HOST = "https://api-singapore.klingai.com"
GENERATE = "/text-to-video/kling-2.6"
_BLOCKED = {"image", "images", "image_url", "audio", "audios", "video", "videos", "mask", "face"}


class KlingVideo:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        _refuse(self.options)
        key = os.environ.get("KLING_API_KEY", "").strip()
        if not key:
            raise FatalStageError(
                "Veo and Kling were not called. KLING_API_KEY is missing. "
                f"Next call is POST {HOST}{GENERATE}."
            )
        script = load_script(job)
        beats = script.get("beats") or []
        if not beats:
            raise FatalStageError("kling: script has no beats")
        for beat in beats:
            if isinstance(beat, dict):
                _refuse(beat)
        resolution = "1080p" if ctx.quality == "final" else "720p"
        out_w, out_h, fps = render_size(ctx)
        clips = job.dir / "clips"
        clips.mkdir(parents=True, exist_ok=True)
        scenes = []
        for index, beat in enumerate(beats):
            sid = int(beat["id"]) if beat.get("id") is not None else index
            dest = clips / f"{sid:02d}.mp4"
            prompt = _prompt(beat, script)[:2500]
            if not dest.is_file():
                src = _generate(key, prompt, resolution, clips / f"{sid:02d}.src.mp4")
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
                "source": "kling",
                "model": "kling-2.6",
            })
        write_manifest(job, scenes, provider="kling", status="done")
        return {"manifest": "clips/manifest.json"}


def _prompt(beat: dict[str, Any], script: dict[str, Any]) -> str:
    lock = str(((script.get("bible") or {}).get("character") or "")).strip()
    raw = str(beat.get("visual_prompt") or beat.get("line") or "")
    for token in ("paper-cutout", "paper cutout", "layered paper", "paper "):
        raw = raw.replace(token, "")
    parts = [
        "Photoreal live-action cinematic 9:16 clip.",
        lock,
        raw.strip(" ,"),
        "Natural light, real fabrics, real sky. No cartoon, no illustration, no paper craft.",
    ]
    return " ".join(p for p in parts if p)


def _refuse(payload: dict[str, Any]) -> None:
    for key, value in payload.items():
        if key in _BLOCKED and value not in (None, "", [], {}):
            raise FatalStageError("kling refuses image, audio, and face uploads")


def _generate(key: str, prompt: str, resolution: str, dest: Path) -> Path:
    body = {
        "prompt": prompt,
        "settings": {
            "audio": "off",
            "resolution": resolution,
            "aspect_ratio": "9:16",
            "duration": 5,
        },
        "options": {"watermark_info": {"enabled": False}},
    }
    created = _request("POST", GENERATE, key, body)
    task_id = str(((created.get("data") or {}).get("id")) or "")
    if not task_id:
        raise FatalStageError("kling: generate returned no task id")
    video = _poll(key, task_id)
    dest.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(video, dest)
    return dest


def _poll(key: str, task_id: str) -> str:
    path = "/tasks?" + urllib.parse.urlencode({"task_ids": task_id})
    for _ in range(48):
        time.sleep(5)
        data = _request("GET", path, key, None)
        rows = data.get("data") or []
        row = rows[0] if isinstance(rows, list) and rows else {}
        status = str(row.get("status") or "")
        if status == "succeeded":
            for item in row.get("outputs") or []:
                if item.get("type") == "video" and item.get("url"):
                    return str(item["url"])
            raise FatalStageError("kling: succeeded task had no video url")
        if status == "failed":
            raise FatalStageError(f"kling: {str(row.get('message') or 'failed')[:200]}")
    raise FatalStageError("kling: generation timed out")


def _request(method: str, path: str, key: str, body: dict[str, Any] | None) -> dict[str, Any]:
    data = None if body is None else json.dumps(body).encode()
    last = ""
    payload: dict[str, Any] = {}
    for attempt in range(4):
        req = urllib.request.Request(HOST + path, data=data, method=method)
        req.add_header("Authorization", f"Bearer {key}")
        req.add_header("Accept", "application/json")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
            last = f"kling: HTTP {exc.code} {_safe(detail, key)}"
            if exc.code != 429 or attempt == 3 or quota_exhausted(detail):
                raise FatalStageError(last) from exc
            time.sleep(2.0 ** (attempt + 1))
    else:
        raise FatalStageError(last)
    if payload.get("code") not in (0, None):
        raise FatalStageError(f"kling: {_safe(str(payload.get('message') or payload.get('code'))[:200], key)}")
    return payload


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
