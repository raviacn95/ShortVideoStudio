"""Shot-list planning and review rules from shot-director (MIT).

Pin: vendor/cinematic-skills @ 0e5b3fe575740cd022d9ffdec7b7568684c885a5 (skills/shot-director)
Repo: https://github.com/AustinZ21/cinematic-skills  (move vocabulary adapted from Adrian Punk's guide, see NOTICE.md)

The skill is read, not re-typed: the shot-table header and the reference list come from the installed
`.agents/skills/shot-director/SKILL.md`. On top of it this module offers the mechanical part of its review
rules, so a plan can be linted before any clip is generated:
  * a shot has a purpose, a move, a sealed start -> end frame and holds;
  * frame 0 is a composed poster, never black;
  * in 9:16 a truck or a pan reads narrow, so it is flagged;
  * a wide shot needs a scale reference;
  * the beat grid: one beat is 60/BPM s and a 4/4 bar is 240/BPM s.
`still-to-film`, the other skill in that repo, is not used.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / ".agents" / "skills" / "shot-director"
VENDOR = ROOT / "vendor" / "cinematic-skills"
PIN = "0e5b3fe575740cd022d9ffdec7b7568684c885a5"
CREDIT = "Shot planning: shot-director by AustinZ21 (MIT), moves adapted from Adrian Punk"
BRIEF = "shot-brief.md"
NARROW_IN_VERTICAL = ("truck", "pan")
_ROW = re.compile(r"^\|(.+)\|\s*$")


def skill_text() -> str:
    path = SKILL_DIR / "SKILL.md"
    if not path.is_file():
        raise FileNotFoundError(f"{path} missing: shot-director not installed (pin {PIN})")
    return path.read_text(encoding="utf-8")


def columns() -> list[str]:
    """The shot-table header, read from the skill's 'Shot list format' section."""
    section = skill_text().split("## Shot list format", 1)[1]
    for line in section.splitlines():
        match = _ROW.match(line)
        if match and "---" not in line:
            return [cell.strip() for cell in match.group(1).split("|")]
    raise ValueError("shot-director SKILL.md has no shot table header")


def references() -> list[str]:
    """Reference files the skill lists, in its own order."""
    return re.findall(r"^\| `(references/[a-z-]+\.md)`", skill_text(), re.M)


def beat_seconds(bpm: float) -> float:
    return 60.0 / bpm


def bar_seconds(bpm: float) -> float:
    return 240.0 / bpm


def parse_table(text: str) -> list[dict[str, str]]:
    """Markdown shot table -> one dict per shot, keyed by the skill's column names."""
    header = columns()
    rows: list[dict[str, str]] = []
    for line in text.splitlines():
        match = _ROW.match(line.strip())
        if not match or "---" in line:
            continue
        cells = [cell.strip() for cell in match.group(1).split("|")]
        if cells == header or len(cells) != len(header):
            continue
        rows.append(dict(zip(header, cells)))
    return rows


def review(rows: list[dict[str, str]], ratio: str = "9:16") -> list[str]:
    """Mechanical checks from the skill's rules. Empty list means nothing to flag."""
    header = columns()
    purpose, move, frames, holds, size = (header[2], header[5], header[6], header[7], header[3])
    notes: list[str] = []
    for index, row in enumerate(rows, 1):
        tag = f"shot {row.get(header[0]) or index}"
        if not row.get(purpose):
            notes.append(f"{tag}: no purpose; if it teaches or moves nothing, cut it")
        if not row.get(move):
            notes.append(f"{tag}: no move; write 'static' on purpose if there is none")
        elif ratio == "9:16" and any(word in row[move].lower() for word in NARROW_IN_VERTICAL):
            notes.append(f"{tag}: a truck or pan reads narrow in 9:16; prefer tilt, pedestal, crane or depth")
        if "→" not in row.get(frames, "") and "->" not in row.get(frames, ""):
            notes.append(f"{tag}: move is not sealed; give start → end frame")
        if "wide" in row.get(size, "").lower() and "scale" not in row.get(holds, "").lower():
            notes.append(f"{tag}: wide shot without a scale reference in Holds")
    if rows and "black" in rows[0].get(frames, "").lower():
        notes.append("shot 1: frame 0 is the poster; open on a composed frame, never black")
    return notes


def write_brief(out_dir: Path, topic: str, *, duration_s: float = 30.0, bpm: float | None = None, ratio: str = "9:16") -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    lines = [f"# Shot brief: {topic}", "",
             f"- Skill: {SKILL_DIR / 'SKILL.md'} (read its Workflow, then fill the table)",
             f"- Delivery ratio: {ratio}; duration {duration_s:g} s"]
    if bpm:
        lines.append(f"- Beat grid: 1 beat = {beat_seconds(bpm):.3f} s, 1 bar = {bar_seconds(bpm):.3f} s at {bpm:g} BPM")
    lines += ["- References: " + ", ".join(references()), "", "## Shot list", "",
              "| " + " | ".join(columns()) + " |", "|" + "---|" * len(columns()), "",
              "Rules: one main move per shot; every move sealed with start, end, speed and what stays still; "
              "frame 0 is the poster; static first when unsure.", f"Credit line: {CREDIT}", ""]
    path = out_dir / BRIEF
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


class ShotDirector:
    """Pipeline provider. Dry-run records the pin; a real run writes a brief when the job asks for one."""

    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Any, stage: Any, ctx: Any) -> dict[str, str]:
        if ctx.dry_run or not job.params.get("shot_brief"):
            return {"shot_director": PIN}
        bpm = job.params.get("shot_bpm")
        write_brief(job.dir, job.topic, duration_s=float(job.params.get("shot_duration", 30)),
                    bpm=float(bpm) if bpm else None, ratio=str(job.params.get("shot_ratio", "9:16")))
        return {"shot_director": BRIEF}
