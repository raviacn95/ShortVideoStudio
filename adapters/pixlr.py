from __future__ import annotations

import json
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING, Any

from studio.ffmpeg import run
from studio.pipeline import FatalStageError
from studio.visuals.bundle import load_script, render_size, scene_hash, write_manifest

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage

# Pixlr video generator (pixlr.com/dist/generator.*.js). Text-to-video only.
HOST = "https://pixlr.com"
GENERATE = "/api/aif/generate"
STATUS = "/api/aif/generation/{id}"
MODEL = "seedance-2-fast"
CAPABILITY = "text-to-video"
SIZES = {
    "draft": ("480p", 496, 864),
    "final": ("720p", 720, 1280),
}


class PixlrVideo:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        token = os.environ.get("PIXLR_TOKEN", "").strip()
        cookie = os.environ.get("PIXLR_COOKIE", "").strip()
        if not token and not cookie:
            raise FatalStageError(
                "pixlr stopped: PIXLR_TOKEN or PIXLR_COOKIE is missing. "
                f"Next call is POST {HOST}{GENERATE} then GET {HOST}{STATUS}. Not called."
            )
        script = load_script(job)
        beats = script.get("beats") or []
        if not beats:
            raise FatalStageError("pixlr: script has no beats")
        out_w, out_h, fps = render_size(ctx)
        quality, width, height = SIZES["final" if ctx.quality == "final" else "draft"]
        clips = job.dir / "clips"
        clips.mkdir(parents=True, exist_ok=True)
        scenes = []
        for beat in beats:
            sid = int(beat.get("id", 0))
            dest = clips / f"{sid:02d}.mp4"
            prompt = str(beat.get("visual_prompt") or beat.get("line") or "")[:3000]
            if not dest.is_file():
                src = _generate(token, cookie, prompt, quality, width, height, clips / f"{sid:02d}.src.mp4")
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
                "source": "pixlr",
                "model": MODEL,
            })
        write_manifest(job, scenes, provider="pixlr", status="done")
        return {"manifest": "clips/manifest.json"}


def _generate(token: str, cookie: str, prompt: str, quality: str, width: int, height: int, dest: Path) -> Path:
    fields = {
        "model": MODEL,
        "capability": CAPABILITY,
        "amount": "1",
        "prompt": prompt,
        "width": str(width),
        "height": str(height),
        "quality": quality,
        "aspect": "9:16",
        "duration": "5",
        "generate_audio": "false",
        "personal": "true",
    }
    body = _post(token, cookie, fields)
    if not body.get("status"):
        raise FatalStageError(f"pixlr: {body.get('message') or 'generate failed'}")
    gid = _generation_id(body.get("data") or {})
    video = _poll(token, cookie, gid)
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(video, headers=_headers(cookie))
    with urllib.request.urlopen(req, timeout=120) as resp:
        dest.write_bytes(resp.read())
    return dest


def _generation_id(data: dict[str, Any]) -> str:
    gens = data.get("generations") or []
    if not gens:
        raise FatalStageError("pixlr: generate returned no generation id")
    first = gens[0]
    if isinstance(first, dict):
        gid = str(first.get("_id") or first.get("id") or "")
    else:
        gid = str(first)
    if not gid:
        raise FatalStageError("pixlr: generate returned no generation id")
    return gid


def _poll(token: str, cookie: str, gid: str) -> str:
    url = HOST + STATUS.format(id=urllib.parse.quote(gid))
    if token:
        url += "?token=" + urllib.parse.quote(token)
    for _ in range(60):
        time.sleep(5)
        req = urllib.request.Request(url, headers=_headers(cookie))
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        if not body.get("status"):
            continue
        data = body.get("data") or {}
        state = data.get("status")
        if state == "failed":
            raise FatalStageError(f"pixlr: {data.get('error') or 'generation failed'}")
        if state == "completed":
            for item in data.get("resources") or []:
                if item.get("type") == "video" and item.get("url"):
                    return str(item["url"])
            raise FatalStageError("pixlr: completed generation had no video url")
    raise FatalStageError("pixlr: generation timed out")


def _post(token: str, cookie: str, fields: dict[str, str]) -> dict[str, Any]:
    boundary = "pixlrBoundary7f3a"
    chunks: list[bytes] = []
    for key, value in fields.items():
        chunks.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{key}\"\r\n\r\n{value}\r\n".encode()
        )
    chunks.append(f"--{boundary}--\r\n".encode())
    url = HOST + GENERATE
    if token:
        url += "?token=" + urllib.parse.quote(token)
    headers = _headers(cookie)
    headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
    req = urllib.request.Request(url, data=b"".join(chunks), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _headers(cookie: str) -> dict[str, str]:
    headers = {"Accept": "application/json"}
    if cookie:
        headers["Cookie"] = cookie
    return headers


def _fit(src: Path, dest: Path, seconds: float, w: int, h: int, fps: int) -> None:
    run([
        "-i", str(src),
        "-t", f"{seconds:.3f}",
        "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps}",
        "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
        str(dest),
    ])
