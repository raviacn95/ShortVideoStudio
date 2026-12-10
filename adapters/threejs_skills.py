"""three.js reference skills (CloudAI-X/threejs-skills, MIT) for the fx3d/ scenes.

Pin: vendor/threejs-skills @ 0e181866f095b5f06d005133876e926515390d95
Repo: https://github.com/CloudAI-X/threejs-skills

Thirteen skill docs are installed verbatim as `.agents/skills/threejs-*`. They are documentation: nothing here
renders. This module finds the right one for a task by matching its words against each skill's own
`description:` line, and writes a short brief listing the files to read. The docs target three.js r186 while
`fx3d/package.json` pins ^0.187, so `fx3d_version()` lets a caller see that gap before trusting an API detail.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SKILLS_DIR = ROOT / ".agents" / "skills"
VENDOR = ROOT / "vendor" / "threejs-skills"
PIN = "0e181866f095b5f06d005133876e926515390d95"
TARGET_RELEASE = "r186"
CREDIT = "three.js reference: threejs-skills by CloudAI-X (MIT)"
BRIEF = "threejs-brief.md"
SKILLS = ("threejs-animation", "threejs-asset-pipeline", "threejs-fundamentals", "threejs-geometry",
          "threejs-interaction", "threejs-lighting", "threejs-loaders", "threejs-materials",
          "threejs-performance", "threejs-postprocessing", "threejs-react-three-fiber", "threejs-shaders",
          "threejs-textures")
_WORD = re.compile(r"[a-z0-9]{3,}")
_FRONT = re.compile(r"^description:\s*(.+)$", re.M)


def skill_path(name: str) -> Path:
    if name not in SKILLS:
        raise KeyError(f"three.js skill {name!r} not in {SKILLS}")
    path = SKILLS_DIR / name / "SKILL.md"
    if not path.is_file():
        raise FileNotFoundError(f"{path} missing: threejs-skills not installed (pin {PIN})")
    return path


def description(name: str) -> str:
    match = _FRONT.search(skill_path(name).read_text(encoding="utf-8"))
    if not match:
        raise ValueError(f"{name}: SKILL.md has no description line")
    return match.group(1).strip().strip('"')


def find(query: str, limit: int = 3) -> list[str]:
    """Skills whose name or description share the most words with the query (best first, no zero scores)."""
    wanted = set(_WORD.findall(query.lower()))
    scored: list[tuple[int, str]] = []
    for name in SKILLS:
        words = set(_WORD.findall(f"{name.replace('-', ' ')} {description(name)}".lower()))
        score = len(wanted & words)
        if score:
            scored.append((-score, name))
    return [name for _, name in sorted(scored)[:limit]]


def fx3d_version() -> str | None:
    """The three version fx3d/ asks for, e.g. '^0.187.0'; None when fx3d has no package.json."""
    path = ROOT / "fx3d" / "package.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8")).get("dependencies", {}).get("three")


def write_brief(out_dir: Path, task: str) -> Path:
    names = find(task) or ["threejs-fundamentals"]
    out_dir.mkdir(parents=True, exist_ok=True)
    lines = [f"# three.js brief: {task}", "", f"Docs target three.js {TARGET_RELEASE}; fx3d asks for {fx3d_version() or 'n/a'}. "
             "Check an API against the installed version before relying on it.", ""]
    lines += [f"- {skill_path(name)}: {description(name)}" for name in names]
    lines += ["", f"Credit line: {CREDIT}", ""]
    path = out_dir / BRIEF
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


class ThreeJsSkills:
    """Pipeline provider. Dry-run records the pin; a real run writes a brief when `three_task` is set."""

    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Any, stage: Any, ctx: Any) -> dict[str, str]:
        task = job.params.get("three_task")
        if ctx.dry_run or not task:
            return {"threejs_skills": PIN}
        write_brief(job.dir, str(task))
        return {"threejs_skills": BRIEF}
