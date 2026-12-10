"""Thin wrapper over the Hypit CLI (hypit-ai/hypit, npm @hypit/hypit, pinned in configs/repos.yaml).

Installed per project, never globally:
    npm install --prefix vendor/hypit @hypit/hypit@0.3.7     (needs Node >= 22.15)

Hypit builds videos from authored SVML "Run sources" inside a Hypit project (a package.json
with "hypit": {"project": true}). That authoring is agent work, so it is optional here; the
everyday pipeline uses Hypit's reference-pacing idea natively (studio/clip/reference.py).

Never use Hypit's face-swap / likeness cloning: it conflicts with this repo's consent rules.

License: Apache-2.0 with conditions - fine for our own (commercial) work; no hosted
multi-tenant service or resale without Hypit.AI's written OK; keep Hypit's name/logo in
any CLI output or report we show.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from studio.pipeline import FatalStageError

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.3.7"
_TIMEOUT_S = 120
_BUILD_TIMEOUT_S = 3600


def launcher(root: Path = ROOT) -> Path:
    path = root / "vendor" / "hypit" / "node_modules" / "@hypit" / "hypit" / "bin" / "hypit.mjs"
    if not path.is_file():
        raise FatalStageError(f"hypit: not installed; run `npm install --prefix vendor/hypit @hypit/hypit@{VERSION}`")
    return path


def available(root: Path = ROOT) -> bool:
    try:
        return VERSION in run(["version"], root=root, json_out=False)
    except FatalStageError:
        return False


def run(args: list[str], *, project: Path | None = None, root: Path = ROOT,
        json_out: bool = True, timeout: int = _TIMEOUT_S) -> Any:
    cmd = ["node", str(launcher(root)), *args]
    if project is not None:
        cmd += ["--project", str(project)]
    if json_out:
        cmd.append("--json")
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise FatalStageError(f"hypit {args[0]}: {exc}") from exc
    if done.returncode != 0:
        raise FatalStageError(f"hypit {args[0]} failed: {(done.stderr or done.stdout).strip()[-300:]}")
    return json.loads(done.stdout) if json_out else done.stdout


def check(source: Path, project: Path) -> Any:
    return run(["check", str(source)], project=project)


def plan(run_source: Path, project: Path) -> Any:
    return run(["plan", str(run_source)], project=project)


def build(run_source: Path, project: Path) -> Any:
    """Submits a Build and follows it. Check `pricing` first: providers may bill."""
    return run(["build", str(run_source), "--follow"], project=project, timeout=_BUILD_TIMEOUT_S)
