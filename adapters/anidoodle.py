"""Code-drawn doodle films and stills via anidoodle (Apache-2.0).

Pin: vendor/anidoodle @ 4ae27d2c281fcfd01bce87ab13dc5ad4df81a795
Repo: https://github.com/alexgreensh/anidoodle  (Copyright 2026 Alex Greenshpun)

Used as an insert source: 9:16 hand-drawn explainer plates and timelapses that the
assemble stage can cut in next to stock footage. Needs Node >= 20, FFmpeg and the
Playwright Chromium build. Nothing here installs anything: `ready()` says what is missing.

Never run: tools/soundfetch.mjs (373 MB optional sound pack; adds CC BY room IRs that need
credit). Scores render fine without it. The film is built by the engine from a project
scaffolded under jobs/<job>/anidoodle, so authoring the art module stays agent work.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "vendor" / "anidoodle" / "skills" / "anidoodle"
ENGINE = SKILL / "engine"
PIN = "4ae27d2c281fcfd01bce87ab13dc5ad4df81a795"
CREDIT = "Drawn in code with anidoodle by Alex Greenshpun, Apache-2.0"
FORMATS = ("9x16", "1x1", "4x5", "16x9")
_NAME = re.compile(r"^[a-zA-Z][a-zA-Z0-9]*$")  # scaffold turns it into a module and export name


def _check_name(film: str) -> str:
    if not _NAME.match(film):
        raise ValueError(f"anidoodle film name {film!r} must be a bare identifier")
    return film


def _node() -> str:
    node = shutil.which("node")
    if not node:
        raise FileNotFoundError("node is not on PATH (anidoodle needs Node >= 20)")
    return node


def scaffold_command(project: Path, film: str, *, fmt: str = "9x16", duration_s: int = 20) -> list[str]:
    if fmt not in FORMATS:
        raise ValueError(f"anidoodle format {fmt!r} not in {FORMATS}")
    return [_node(), str(ENGINE / "tools" / "scaffold.mjs"), str(project),
            "--film", _check_name(film), "--format", fmt, "--duration", str(int(duration_s))]


def render_command(film: str, output: Path, *, scale: float = 1.0) -> list[str]:
    """Run with cwd=project: every tool resolves src/canvas-core/<film>.ts against the cwd."""
    return [_node(), str(Path("tools") / "render.mjs"), _check_name(film), "--out", str(output),
            "--scale", str(scale)]


def ship_command(film: str, *, shapes: str = "9x16") -> list[str]:
    """Launch-film kit: render, poster, captions and delivery checks for each frame shape."""
    return [_node(), str(Path("tools") / "launch.mjs"), "ship", _check_name(film), "--shapes", shapes]


def ready(project: Path) -> list[str]:
    """What is missing before a render can run. Empty means ready."""
    missing: list[str] = []
    if not (ENGINE / "tools" / "render.mjs").is_file():
        missing.append(f"vendor/anidoodle not cloned at {PIN}")
    if not shutil.which("ffmpeg"):
        missing.append("ffmpeg is not on PATH")
    if not (project / "node_modules").is_dir():
        missing.append(f"run `npm install` in {project}")
    return missing


def env() -> dict[str, str]:
    out = os.environ.copy()
    out["DO_NOT_TRACK"] = "1"  # anidoodle collects nothing; this keeps the npm tools quiet too
    return out


def render_film(project: Path, film: str, output: Path, *, timeout_s: float = 1800) -> Path:
    problems = ready(project)
    if problems:
        raise FileNotFoundError("anidoodle: " + "; ".join(problems))
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(render_command(film, output), check=True, env=env(), cwd=project, timeout=timeout_s)
    if not output.is_file() or output.stat().st_size < 1000:
        raise RuntimeError(f"anidoodle wrote no video at {output}")
    return output


class Anidoodle:
    """Pipeline provider. Dry-run records the pin; a real run renders job.params['anidoodle_film']."""

    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Any, stage: Any, ctx: Any) -> dict[str, str]:
        film = job.params.get("anidoodle_film")
        project = job.params.get("anidoodle_dir")
        if ctx.dry_run or not (film and project):
            return {"anidoodle": PIN}
        render_film(Path(str(project)), str(film), job.dir / "clips" / "anidoodle.mp4")
        return {"anidoodle": "clips/anidoodle.mp4", "credit": CREDIT}
