"""Parametric explainer clips via huashu-art-motion (MIT).

Pin: vendor/huashu-art-motion @ c1ec25f0f632c0bb392e6f92c5a9b535c3b8ba40
Repo: https://github.com/alchaincyf/huashu-art-motion  (Huashu / alchaincyf)

The skill's engine turns one JSON spec (a grammar id, a duration, a size, data and cues) into
a frame-exact mp4 by drawing every frame in headless Chromium and encoding with FFmpeg. The
nine explainer grammars (Kurzgesagt, Vox, whiteboard, 3Blue1Brown, storytime, kinetic type,
keynote, finance chart, ...) each ship an example spec; `spec_from_example()` starts from one
and changes only the fields you pass, so a vertical 9:16 insert is one call.

Needs uv, FFmpeg and a Playwright Chromium build. Nothing here downloads one: pin
HUASHU_PLAYWRIGHT (default below) to the Playwright version whose browser is already in
%LOCALAPPDATA%\\ms-playwright, or run `uv run --with playwright playwright install chromium`
yourself once. The skill's optional cloud/image-model steps are not used.
"""
from __future__ import annotations

import copy
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "vendor" / "huashu-art-motion"
ENGINE = SKILL / "scripts" / "engine"
PIN = "c1ec25f0f632c0bb392e6f92c5a9b535c3b8ba40"
CREDIT = "Animation grammar: huashu-art-motion by Huashu (alchaincyf), MIT"
PLAYWRIGHT = os.environ.get("HUASHU_PLAYWRIGHT", "playwright==1.58.0")
VERTICAL = (1080, 1920)


def examples() -> dict[str, Path]:
    """Grammar id -> its bundled example spec."""
    out: dict[str, Path] = {}
    for path in sorted((ENGINE / "examples").glob("*.json")):
        grammar = str(json.loads(path.read_text(encoding="utf-8")).get("grammar") or path.stem)
        out[grammar] = path
    return out


def spec_from_example(grammar: str, *, size: tuple[int, int] = VERTICAL, duration_s: float | None = None,
                      data: dict[str, Any] | None = None) -> dict[str, Any]:
    """A new spec from a bundled example. The example file is never edited."""
    found = examples()
    if grammar not in found:
        raise KeyError(f"huashu grammar {grammar!r} not in {sorted(found)}")
    spec = copy.deepcopy(json.loads(found[grammar].read_text(encoding="utf-8")))
    spec["width"], spec["height"] = int(size[0]), int(size[1])
    if duration_s is not None:
        spec["duration"] = float(duration_s)
    if data:
        spec["data"] = {**spec.get("data", {}), **data}
    return spec


def _uv() -> str:
    uv = shutil.which("uv")
    if not uv:
        raise FileNotFoundError("uv is not on PATH (huashu-art-motion runs through `uv run`)")
    return uv


def render_command(spec_file: Path, output: Path, *, fps: int = 30, alpha: bool = False) -> list[str]:
    # --no-project: the skill sits under this repo, and uv would otherwise build the studio's own pyproject.
    cmd = [_uv(), "run", "--no-project", "--with", PLAYWRIGHT, "python", str(ENGINE / "render.py"),
           "--spec", str(spec_file), "--out", str(output), "--fps", str(int(fps))]
    return cmd + (["--alpha"] if alpha else [])


def audit_command(spec_file: Path, report: Path) -> list[str]:
    """Layout audit: text off-frame, too small or overlapping. Renders no video."""
    return [_uv(), "run", "--no-project", "--with", PLAYWRIGHT, "python", str(ENGINE / "render.py"),
            "--spec", str(spec_file), "--audit", str(report)]


def run_env() -> dict[str, str]:
    """Upstream reads its JSON and scripts with the default codec, which is cp1252 on Windows."""
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def render_spec(spec: dict[str, Any], output: Path, *, fps: int = 30, timeout_s: float = 900) -> Path:
    if not (ENGINE / "render.py").is_file():
        raise FileNotFoundError(f"vendor/huashu-art-motion not cloned at {PIN}")
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    spec_file = output.with_suffix(".spec.json")
    spec_file.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
    # cwd is neutral on purpose: `uv run` stalls forever when started inside this repo's tree (verified),
    # even with --no-project. Every path passed to render.py is absolute, so nothing needs the cwd.
    subprocess.run(render_command(spec_file, output, fps=fps), check=True, env=run_env(),
                   cwd=tempfile.gettempdir(), timeout=timeout_s)
    if not output.is_file() or output.stat().st_size < 1000:
        raise RuntimeError(f"huashu-art-motion wrote no video at {output}")
    return output


class HuashuMotion:
    """Pipeline provider. Dry-run records the pin; a real run renders job.params['huashu_spec'] (a JSON path)."""

    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Any, stage: Any, ctx: Any) -> dict[str, str]:
        spec_path = job.params.get("huashu_spec")
        if ctx.dry_run or not spec_path:
            return {"huashu_motion": PIN}
        spec = json.loads(Path(str(spec_path)).read_text(encoding="utf-8"))
        render_spec(spec, job.dir / "clips" / "huashu.mp4")
        return {"huashu_motion": "clips/huashu.mp4", "credit": CREDIT}
