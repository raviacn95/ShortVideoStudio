from __future__ import annotations

import base64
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
from studio.visuals.route import quota_exhausted

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage

# Veo 3.1 shut down 2026-10-22. Gemini Omni Flash is the Gemini API video model.
# https://ai.google.dev/gemini-api/docs/omni
HOST = "https://generativelanguage.googleapis.com/v1beta"
GENERATE = "/interactions"
MODEL = "gemini-omni-1.1-flash"
_BLOCKED = {"image", "images", "image_url", "audio", "audios", "video", "videos", "mask", "face"}


class VeoVideo:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        _refuse(self.options)
        key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not key:
            raise FatalStageError(
                "Veo and Kling were not called. GEMINI_API_KEY is missing. "
                f"Next call is POST {HOST}{GENERATE}."
            )
        script = load_script(job)
        beats = script.get("beats") or []
        if not beats:
            raise FatalStageError("veo: script has no beats")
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
            prompt = _prompt(beat, script)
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
                "source": "veo",
                "model": MODEL,
            })
        write_manifest(job, scenes, provider="veo", status="done")
        return {"manifest": "clips/manifest.json"}


def _refuse(payload: dict[str, Any]) -> None:
    for key, value in payload.items():
        if key in _BLOCKED and value not in (None, "", [], {}):
            raise FatalStageError("veo refuses image, audio, and face uploads")


def _prompt(beat: dict[str, Any], script: dict[str, Any]) -> str:
    lock = str(((script.get("bible") or {}).get("character") or "")).strip()
    raw = str(beat.get("visual_prompt") or beat.get("line") or "")
    for token in ("paper-cutout", "paper cutout", "layered paper", "paper "):
        raw = raw.replace(token, "")
    seconds = max(3, min(8, round(float(beat.get("duration") or 4))))
    parts = [
        f"Photoreal live-action cinematic {seconds}-second 9:16 clip.",
        lock,
        raw.strip(" ,"),
        "Natural light, real fabrics, real sky. No cartoon, no illustration, no paper craft.",
    ]
    return " ".join(p for p in parts if p)[:1000]


def _generate(key: str, prompt: str, resolution: str, dest: Path) -> Path:
    body = {
        "model": MODEL,
        "input": prompt,
        "background": False,
        "store": False,
        "stream": False,
        "response_format": {
            "type": "video",
            "aspect_ratio": "9:16",
            "resolution": resolution,
        },
    }
    data = _request("POST", GENERATE, key, body)
    data = _wait(key, data)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(_video_bytes(data, key))
    return dest


def _wait(key: str, data: dict[str, Any]) -> dict[str, Any]:
    status = str(data.get("status") or "")
    if status in ("", "completed"):
        return data
    name = str(data.get("id") or "")
    if not name:
        raise FatalStageError("veo: generate returned no interaction id")
    for _ in range(48):
        time.sleep(5)
        data = _request("GET", f"{GENERATE}/{name}", key, None)
        if data.get("error"):
            raise FatalStageError(f"veo: {_safe(str(data.get('error'))[:200], key)}")
        if str(data.get("status") or "") in ("completed", "failed"):
            if str(data.get("status")) == "failed":
                raise FatalStageError(f"veo: {_safe(str(data.get('error') or 'failed')[:200], key)}")
            return data
    raise FatalStageError("veo: generation timed out")


def _video_bytes(data: dict[str, Any], key: str) -> bytes:
    for step in data.get("steps") or []:
        if step.get("type") != "model_output":
            continue
        for item in step.get("content") or []:
            blob = item.get("data")
            if blob:
                return base64.b64decode(blob)
            uri = item.get("uri") or item.get("url")
            if uri:
                return _download(key, str(uri))
    raise FatalStageError("veo: completed interaction had no video")


def _request(method: str, path: str, key: str, body: dict[str, Any] | None) -> dict[str, Any]:
    url = path if path.startswith("http") else HOST + path
    payload = None if body is None else json.dumps(body).encode()
    last = ""
    for attempt in range(4):
        req = urllib.request.Request(url, data=payload, method=method)
        req.add_header("x-goog-api-key", key)
        req.add_header("Accept", "application/json")
        if payload is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                raw = resp.read()
            if not raw:
                return {}
            return json.loads(raw.decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
            last = f"veo: HTTP {exc.code} {_safe(detail, key)}"
            if exc.code != 429 or attempt == 3 or quota_exhausted(detail):
                raise FatalStageError(last) from exc
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            delay = min(60.0, float(retry_after)) if retry_after and retry_after.replace(".", "", 1).isdigit() else 2.0 ** (attempt + 1)
            time.sleep(delay)
    raise FatalStageError(last)


def _download(key: str, url: str) -> bytes:
    req = urllib.request.Request(url)
    req.add_header("x-goog-api-key", key)
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return resp.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        raise FatalStageError(f"veo: download HTTP {exc.code} {_safe(detail, key)}") from exc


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
