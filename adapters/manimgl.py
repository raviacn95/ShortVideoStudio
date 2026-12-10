"""Explanatory math/diagram inserts via ManimGL (3b1b/manim, MIT).

Pin: vendor/manim @ fafa083a4fb274bba9cabde0b6e2f50ba6da0622  (pip name `manimgl`, module `manimlib`)
Repo: https://github.com/3b1b/manim  (Copyright 3Blue1Brown LLC and contributors)

This is 3Blue1Brown's engine, not the Community Edition (`manim` on PyPI). It runs in its own
virtualenv at vendor/manim/.venv so its numpy/scipy/moderngl pins never touch the studio
interpreter, and it is called as a subprocess like the Node tools. Create it once:

    py -3.13 -m venv vendor/manim/.venv
    vendor/manim/.venv/Scripts/python -m pip install -e vendor/manim
    vendor/manim/.venv/Scripts/python -m pip install -r vendor/manim/requirements.txt

The second install is required: at the pinned commit setup.cfg omits `av`, `validators` and
`wgpu`, which `import manimlib` needs. Or point MANIMGL_PYTHON at any interpreter that has manimgl installed. Scenes use Text, not
Tex, so no LaTeX install is needed. Rendering needs an OpenGL context (a window system is
enough; there is no headless GPU path on this PC).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "vendor" / "manim"
PIN = "fafa083a4fb274bba9cabde0b6e2f50ba6da0622"
CREDIT = "Animation: ManimGL by Grant Sanderson (3Blue1Brown), MIT"
_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

_SCENE = '''from manimlib import *


class {scene}(Scene):
    def construct(self):
        title = Text({title}, font_size=64, weight=BOLD).to_edge(UP, buff=1.0)
        self.play(Write(title), run_time=0.8)
        rows = VGroup(*[Text(t, font_size=44) for t in {lines}]).arrange(DOWN, buff=0.6).next_to(title, DOWN, buff=0.9)
        rows.set_max_width(self.camera.frame.get_width() - 0.8)
        for row in rows:
            self.play(FadeIn(row, shift=0.3 * UP), run_time=0.6)
            self.wait(0.4)
        self.wait(1.0)
'''


def python_exe(root: Path = ROOT) -> Path:
    override = os.environ.get("MANIMGL_PYTHON")
    if override:
        return Path(override)
    venv = root / "vendor" / "manim" / ".venv"
    exe = venv / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    if not exe.is_file():
        raise FileNotFoundError(
            "manimgl: no interpreter. Run `py -3.13 -m venv vendor/manim/.venv` then "
            "`vendor/manim/.venv/Scripts/python -m pip install -e vendor/manim -r vendor/manim/requirements.txt`, "
            "or set MANIMGL_PYTHON")
    return exe


def available(root: Path = ROOT) -> bool:
    try:
        exe = python_exe(root)
    except FileNotFoundError:
        return False
    probe = subprocess.run([str(exe), "-c", "import manimlib"], capture_output=True, timeout=120)
    return probe.returncode == 0


def render_command(scene_file: Path, scene: str, out_dir: Path, name: str, *,
                   width: int = 1080, height: int = 1920, fps: int = 30, python: Path | None = None) -> list[str]:
    if not _NAME.match(scene):
        raise ValueError(f"manimgl scene {scene!r} must be a Python identifier")
    if not _NAME.match(name):
        raise ValueError(f"manimgl file name {name!r} must be a Python identifier")
    exe = python or python_exe()
    return [str(exe), "-m", "manimlib", str(scene_file), scene, "-w",
            "-r", f"{int(width)}x{int(height)}", "--fps", str(int(fps)),
            "--video_dir", str(out_dir), "--file_name", name]


def scene_source(title: str, lines: list[str], scene: str = "StudioInsert") -> str:
    """A text-reveal scene. Strings go through json.dumps, so a line can never inject code."""
    if not _NAME.match(scene):
        raise ValueError(f"manimgl scene {scene!r} must be a Python identifier")
    return _SCENE.format(scene=scene, title=json.dumps(title), lines=json.dumps(list(lines)))


def render_scene(scene_file: Path, scene: str, output: Path, *, width: int = 1080, height: int = 1920,
                 fps: int = 30, timeout_s: float = 1800) -> Path:
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    name = output.stem.replace("-", "_")
    if not _NAME.match(name):
        name = "manim_" + re.sub(r"\W", "_", name)
    cmd = render_command(scene_file, scene, output.parent, name, width=width, height=height, fps=fps)
    subprocess.run(cmd, check=True, cwd=scene_file.parent, timeout=timeout_s)
    written = output.parent / f"{name}.mp4"
    if not written.is_file() or written.stat().st_size < 1000:
        raise RuntimeError(f"manimgl wrote no video at {written}")
    if written != output:
        written.replace(output)
    return output


class ManimGL:
    """Pipeline provider. Dry-run records the pin; a real run renders job.params['manim_scene']."""

    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Any, stage: Any, ctx: Any) -> dict[str, str]:
        scene_file = job.params.get("manim_file")
        scene = job.params.get("manim_scene")
        if ctx.dry_run or not (scene_file and scene):
            return {"manimgl": PIN}
        render_scene(Path(str(scene_file)), str(scene), job.dir / "clips" / "manimgl.mp4")
        return {"manimgl": "clips/manimgl.mp4", "credit": CREDIT}
