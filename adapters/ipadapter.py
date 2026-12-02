"""Same-face shots via a ComfyUI server that already has IPAdapter Plus.

GPL-3.0. cubiq/ComfyUI_IPAdapter_plus @ a0f451a5113cf9becb0847b92884cb10cbdec0ef.
The plugin is not vendored. This PC has no GPU, so the call is a no-op
unless COMFY_URL and COMFY_IPADAPTER_WORKFLOW are both set.
"""
from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage

REPO = "cubiq/ComfyUI_IPAdapter_plus"
COMMIT = "a0f451a5113cf9becb0847b92884cb10cbdec0ef"
LICENSE = "GPL-3.0"


def build_request(reference: Path, prompts: list[str], seed: int) -> dict[str, Any]:
    return {
        "repo": REPO,
        "commit": COMMIT,
        "license": LICENSE,
        "reference": str(reference),
        "weight": 0.8,
        "seed": seed,
        "prompts": prompts,
        "nodes": ["IPAdapterUnifiedLoader", "IPAdapterAdvanced"],
    }


def condition(reference: Path, prompt: str, dest: Path, seed: int) -> bool:
    base = os.environ.get("COMFY_URL", "").rstrip("/")
    template = os.environ.get("COMFY_IPADAPTER_WORKFLOW", "")
    if not base or not template or not reference.is_file():
        return False
    graph = json.loads(Path(template).read_text(encoding="utf-8"))
    body = json.dumps(graph).replace("{{PROMPT}}", prompt).replace("{{SEED}}", str(seed))
    name = reference.name
    upload = urllib.request.Request(
        f"{base}/upload/image",
        data=reference.read_bytes(),
        headers={"User-Agent": "ShortVideoStudio/1", "Content-Type": "application/octet-stream"},
        method="POST",
    )
    # shortcut: raw bytes, not multipart. Upgrade when the Comfy upload rejects it.
    try:
        with urllib.request.urlopen(upload, timeout=60):
            pass
        queued = urllib.request.Request(
            f"{base}/prompt",
            data=body.replace("{{IMAGE}}", name).encode(),
            headers={"User-Agent": "ShortVideoStudio/1", "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(queued, timeout=120) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except OSError:
        return False
    image = payload.get("image")
    if not isinstance(image, str) or not Path(image).is_file():
        return False
    dest.write_bytes(Path(image).read_bytes())
    return dest.stat().st_size > 20_000


class IpAdapter:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        from studio.pipeline import FatalStageError

        path = job.dir / "ipadapter_request.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        hero = job.dir / "stills" / "photo" / "chhath_character.jpg"
        path.write_text(json.dumps(build_request(hero, [], self.options.get("seed", 41))), encoding="utf-8")
        if ctx.dry_run:
            return {"ipadapter_request": "ipadapter_request.json"}
        raise FatalStageError(
            "IPAdapter needs a remote ComfyUI with cubiq/ComfyUI_IPAdapter_plus "
            f"@{COMMIT} ({LICENSE}). Set COMFY_URL and COMFY_IPADAPTER_WORKFLOW. "
            f"Request: {path.as_posix()}"
        )
