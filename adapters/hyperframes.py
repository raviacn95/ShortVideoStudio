"""Local HTML-to-MP4 via HyperFrames. No HeyGen account, cloud, or telemetry.

Pin: heygen-com/hyperframes @ 583a35eed9751fa82a1eca92ebe07e958f24bced
CLI: hyperframes@0.10.10. Needs Node >= 22.19 and FFmpeg.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

PIN = "583a35eed9751fa82a1eca92ebe07e958f24bced"
CLI = "hyperframes@0.10.10"


def render_command(output: Path, *, quality: str = "draft") -> list[str]:
    npx = shutil.which("npx")
    if not npx:
        raise FileNotFoundError("npx is not on PATH")
    grade = "delivery" if quality == "final" else "draft"
    return [npx, "--yes", CLI, "render", "--quality", grade, "--output", str(output)]


def render_env() -> dict[str, str]:
    env = os.environ.copy()
    env["HYPERFRAMES_NO_TELEMETRY"] = "1"
    env["DO_NOT_TRACK"] = "1"
    return env


def render_html(project: Path, output: Path, *, quality: str = "draft", timeout_s: float = 180) -> Path:
    if not (project / "index.html").is_file():
        raise FileNotFoundError(f"HyperFrames project needs index.html in {project}")
    cmd = render_command(output, quality=quality)
    if any(token in cmd for token in ("cloud", "lambda", "cloudrun")):
        raise RuntimeError("HyperFrames cloud render is not used")
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(cmd, check=True, env=render_env(), timeout=timeout_s, cwd=project)
    if not output.is_file() or output.stat().st_size < 1000:
        raise RuntimeError(f"HyperFrames wrote no video at {output}")
    return output


class HyperFrames:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Any, stage: Any, ctx: Any) -> dict[str, str]:
        if ctx.dry_run or not job.params.get("hyperframes_dir"):
            return {"hyperframes": PIN}
        project = Path(str(job.params["hyperframes_dir"]))
        dest = job.dir / "clips" / "hyperframes.mp4"
        render_html(project, dest, quality=ctx.quality)
        return {"hyperframes": "clips/hyperframes.mp4"}
