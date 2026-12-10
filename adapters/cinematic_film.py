"""Cinematic films with one continuous camera over a board, via exploraX's cinematic-film skill.

Pin: vendor/cinematic-skill @ bf435561c6203f90f971300efe952b68b5ec3417  (MIT, (c) 2026 exploraX)
Repo: https://github.com/Moh4696/cinematic-skill

Skia draws every frame on the CPU. The engine runs in its own virtualenv:

    py -3.13 -m venv vendor/cinematic-skill/.venv
    vendor/cinematic-skill/.venv/Scripts/python -m pip install -r vendor/cinematic-skill/requirements.txt

(or point CINEMATIC_PYTHON at an interpreter that has skia-python, numpy and pillow).

What the studio changes, without editing vendor files:
  * adapters/cinematic_shim is put on PYTHONPATH so Hindi is shaped and timed correctly
  * PYTHONUTF8=1, because the scripts read files without naming an encoding
  * the voice comes from the studio's own TTS, one clip per line (no tts_say / split_takes)
  * vertical renders burn captions inside the safe zone (cinematic_shim/burn_safe.py)
Not used: install.sh (it links the skill into every agent) and tts_say.py --cmd (runs a shell).
A project's scene.py is ordinary Python and is executed: only render projects you trust.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "vendor" / "cinematic-skill"
SCRIPTS = SRC / "skills" / "cinematic-film" / "scripts"
SHIM = Path(__file__).resolve().parent / "cinematic_shim"
PIN = "bf435561c6203f90f971300efe952b68b5ec3417"
CREDIT = "Film engine: cinematic-film by exploraX (Moh4696), MIT"
ALLOWED = ("prep_assets.py", "build_narration.py", "render.py", "build_sfx.py", "mix_soundtrack.py",
           "burn_captions.py", "make_map.py", "fetch_commons.py", "make_beats.py", "split_takes.py")
STYLES = ("highlighter", "redbar", "paper")


def python_exe() -> Path:
    override = os.environ.get("CINEMATIC_PYTHON")
    if override:
        return Path(override)
    exe = SRC / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    if not exe.is_file():
        raise FileNotFoundError(
            "cinematic_film: no interpreter. Run `py -3.13 -m venv vendor/cinematic-skill/.venv` then "
            "`vendor/cinematic-skill/.venv/Scripts/python -m pip install -r vendor/cinematic-skill/requirements.txt`")
    return exe


def available() -> bool:
    try:
        exe = python_exe()
    except FileNotFoundError:
        return False
    if not (SCRIPTS / "engine.py").is_file():
        return False
    return subprocess.run([str(exe), "-c", "import skia, numpy, PIL"], capture_output=True, timeout=120).returncode == 0


def engine_env() -> dict[str, str]:
    path = os.pathsep.join(filter(None, [str(SHIM), os.environ.get("PYTHONPATH")]))
    return {**os.environ, "PYTHONUTF8": "1", "PYTHONPATH": path}


def script_command(name: str, project: Path, *args: str, python: Path | None = None) -> list[str]:
    if name not in ALLOWED:
        raise ValueError(f"cinematic_film: {name!r} is not one of the engine scripts the studio runs")
    return [str(python or python_exe()), str(SCRIPTS / name), "--project", str(project), *args]


def _run(command: list[str], timeout_s: float) -> None:
    done = subprocess.run(command, env=engine_env(), capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout_s)
    if done.returncode:
        tail = (done.stderr or done.stdout)[-1800:]
        raise RuntimeError(f"cinematic_film: {Path(command[1]).name} failed\n{tail}")


def render_film(project: Path, *, size: str = "1080x1920", style: str = "highlighter", music: Path | None = None,
                workers: int = 0, timeout_s: float = 3600) -> Path:
    """Narration lines -> timing, picture, sound effects, mix, captions. Returns out/final.mp4.

    project needs scene.py, script.json, audio/segments.json and audio/lines/segNN.wav.
    """
    project = project.resolve()
    if style not in STYLES:
        raise ValueError(f"cinematic_film: caption style must be one of {STYLES}")
    width, height = (int(part) for part in size.lower().split("x"))
    needed = ("scene.py", "audio/segments.json")
    missing = [name for name in needed if not (project / name).is_file()]
    if missing:
        raise FileNotFoundError(f"cinematic_film: {project} is missing {', '.join(missing)}")

    def step(name: str, *args: str) -> None:
        _run(script_command(name, project, *args), timeout_s)

    step("prep_assets.py")
    step("build_narration.py", "--tail", "3.0")
    step("render.py", "--cues")
    step("build_sfx.py")
    step("render.py", "--size", size, "--out", "out/film.mp4", "--workers", str(int(workers)))
    step("mix_soundtrack.py", *(["--music", str(music.resolve())] if music else []))
    step("burn_captions.py", "--srt-only", "--out", "out/captions.srt")
    final = project / "out" / "final.mp4"
    if height > width:
        _run([str(python_exe()), str(SHIM / "burn_safe.py"), str(SCRIPTS), str(project),
              str(project / "out" / "film.mp4"), str(project / "audio" / "mix.m4a"), style, str(final)], timeout_s)
    else:
        step("burn_captions.py", "--video", "out/film.mp4", "--audio", "audio/mix.m4a", "--style", style,
             "--out", "out/final.mp4")
    if not final.is_file() or final.stat().st_size < 10_000:
        raise RuntimeError(f"cinematic_film: no video at {final}")
    return final


class CinematicFilm:
    """Pipeline provider.

    job.params['heritage_sites'] (list of diorama names, optional 'heritage_lang') builds and renders a
    narrated heritage film; job.params['cinematic_project'] renders a hand-made project folder.
    A dry run, or a job with neither, only records the pin.
    """

    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Any, stage: Any, ctx: Any) -> dict[str, str]:
        sites = job.params.get("heritage_sites")
        project = job.params.get("cinematic_project")
        if ctx.dry_run or not (sites or project):
            return {"cinematic_film": PIN}
        if sites:
            from adapters import heritage_film

            folder = job.dir / "cinematic"
            heritage_film.build_project(folder, [str(s) for s in sites],
                                        str(job.params.get("heritage_lang") or "en"), ctx.cfg)
        else:
            folder = Path(str(project))
        output = job.dir / "clips" / "cinematic.mp4"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(render_film(folder).read_bytes())
        return {"cinematic_film": "clips/cinematic.mp4", "credit": CREDIT}
