"""Thin wrapper for the RicksClips three.js film kit (CC BY 4.0).

Pin: vendor/ricksclips @ d90c1b952320f0fe94e3bbe78fccb5d0028dbf51
Credit: Nur Mohammad Duari / Viral Shorts by CB.
https://github.com/NurMohammadDuari/ricksclips-animation-skill
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "vendor" / "ricksclips" / "RicksClips_Skill_V1.1"
PIN = "d90c1b952320f0fe94e3bbe78fccb5d0028dbf51"
CREDIT = "Animation: RicksClips by Nur Mohammad Duari, CC BY 4.0"


def bake_animatic(episode_dir: Path, script_text: str, *, scale: float = 1.0, step: int = 2) -> Path:
    """Build film.json with the skill's planner, then render an animatic. Skips if the mp4 exists."""
    episode_dir.mkdir(parents=True, exist_ok=True)
    out = episode_dir / "out" / "animatic.mp4"
    if out.exists() and out.stat().st_size > 100_000:
        return out
    script = episode_dir / "script.txt"
    script.write_text(script_text.strip() + "\n", encoding="utf-8")
    subprocess.run(
        ["python", str(SKILL / "tools" / "autofilm.py"), str(episode_dir),
         "--script", str(script), "--lang", "en", "--reuse-cast", "--force"],
        check=True, cwd=ROOT,
    )
    subprocess.run(
        ["node", str(SKILL / "templates" / "threejs_film" / "render.mjs"),
         str(episode_dir / "film.json"), "--animatic", "--scale", str(scale), "--step", str(step)],
        check=True, cwd=ROOT,
    )
    return out


class RicksClips:
    """Pipeline provider. Dry-run only checks the pin; a real bake is bake_animatic()."""

    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Any, stage: Any, ctx: Any) -> dict[str, str]:
        if not (SKILL / "tools" / "autofilm.py").exists():
            raise FileNotFoundError(f"RicksClips skill missing at {SKILL} ({PIN})")
        return {"ricksclips_pin": PIN, "credit": CREDIT, "skill": str(SKILL)}
