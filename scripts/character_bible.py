"""Character bible: one fixed description, reference picture and seed per character, so a person looks the same in
every scene of a documentary. It builds the job list for runs/casestudy/flux_local.py (FLUX.2 klein with reference
images) and refuses scenes that name an unknown character or a character without an anchor picture.

Bible file (JSON):
  {"style": "hand-drawn cartoon, cream background, thick black outlines",
   "characters": {"howard": {"name": "Howard", "description": "a man in his thirties, round glasses, short brown hair",
                             "clothing": "green apron over a white shirt", "age": "thirties",
                             "refs": ["assets/howard_sheet.png"], "seed": 11,
                             "expressions": {"worried": "brow furrowed, small frown"}}}}
Workflow: `anchors` writes one neutral character-sheet job per character without a picture; render those, put the
paths in "refs", then `jobs` writes the scene jobs, each carrying its characters' references and seeds.

usage: python scripts/character_bible.py check BIBLE
       python scripts/character_bible.py anchors BIBLE OUT_DIR   > anchor_jobs.json
       python scripts/character_bible.py jobs BIBLE SCENES OUT_DIR > scene_jobs.json
SCENES is a JSON list: [{"id": "s01", "characters": ["howard"], "action": "pours coffee", "setting": "tiny shop",
                         "expression": {"howard": "worried"}}]
"""
from __future__ import annotations

import json
import sys
import zlib
from dataclasses import dataclass, field
from pathlib import Path

REQUIRED = ("description", "clothing")
SHEET_POSE = "neutral standing pose, full body, front view, plain background, character reference sheet"


@dataclass(frozen=True)
class Character:
    key: str
    name: str
    description: str
    clothing: str
    age: str = ""
    refs: tuple[str, ...] = ()
    seed: int = 0
    expressions: dict[str, str] = field(default_factory=dict)

    def look(self) -> str:
        """The fixed words every prompt carries for this character."""
        age = f", {self.age}" if self.age else ""
        return f"{self.name}: {self.description}{age}, wearing {self.clothing}"


@dataclass(frozen=True)
class Bible:
    style: str
    characters: dict[str, Character]


def stable_seed(key: str) -> int:
    """A seed that does not change between runs or machines."""
    return zlib.crc32(key.encode("utf-8")) % 1_000_000


def load(path: Path) -> tuple[Bible, list[str]]:
    """Read and check a bible; the second value lists every problem found (empty means usable)."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    errors: list[str] = []
    style = str(data.get("style", "")).strip()
    if not style:
        errors.append("style is empty")
    people: dict[str, Character] = {}
    for key, raw in (data.get("characters") or {}).items():
        errors += [f"{key}: {field_name} is empty" for field_name in REQUIRED if not str(raw.get(field_name, "")).strip()]
        refs = tuple(str(r) for r in raw.get("refs", []))
        base = Path(path).parent
        errors += [f"{key}: reference picture not found: {r}" for r in refs if not (base / r).exists()]
        people[key] = Character(key=key, name=raw.get("name", key), description=raw.get("description", ""),
                                clothing=raw.get("clothing", ""), age=raw.get("age", ""), refs=refs,
                                seed=int(raw.get("seed", stable_seed(key))), expressions=dict(raw.get("expressions", {})))
    if not people:
        errors.append("no characters")
    return Bible(style, people), errors


def anchor_jobs(bible: Bible, out_dir: Path) -> list[dict]:
    """One character-sheet job per character that has no reference picture yet."""
    return [{"prompt": f"{bible.style}. {c.look()}. {SHEET_POSE}", "out": str(out_dir / f"{c.key}_sheet.png"),
             "refs": [], "seed": c.seed}
            for c in bible.characters.values() if not c.refs]


def scene_job(bible: Bible, scene: dict, out_dir: Path) -> dict:
    """The generation job for one scene. Raises ValueError for a scene the bible cannot keep consistent."""
    names = scene.get("characters", [])
    missing = [n for n in names if n not in bible.characters]
    if missing:
        raise ValueError(f"scene {scene.get('id')}: unknown character {', '.join(missing)}")
    cast = [bible.characters[n] for n in names]
    unanchored = [c.key for c in cast if not c.refs]
    if unanchored:
        raise ValueError(f"scene {scene.get('id')}: no reference picture yet for {', '.join(unanchored)} (run anchors)")
    feelings = scene.get("expression", {})
    parts = [bible.style, *(c.look() + (f", {c.expressions.get(feelings[c.key], feelings[c.key])}" if c.key in feelings else "")
                            for c in cast)]
    parts.append(f"{scene.get('action', '')} {('in ' + scene['setting']) if scene.get('setting') else ''}".strip())
    parts.append("same character design as the reference pictures")
    once = " and ".join(f"only one {c.name}" for c in cast)   # the 2026-12-10 test drew two Meeras in one scene
    parts.append(f"{once + ', ' if once else ''}no text, no lettering, no signs with words")
    base = Path(scene.get("_base", "."))
    return {"prompt": ". ".join(p for p in parts if p), "out": str(out_dir / f"{scene['id']}.png"),
            "refs": [str(base / r) for c in cast for r in c.refs],
            "seed": stable_seed(f"{scene['id']}:{','.join(names)}")}


def scene_jobs(bible: Bible, scenes: list[dict], out_dir: Path, base: Path = Path(".")) -> list[dict]:
    return [scene_job(bible, {**s, "_base": str(base)}, out_dir) for s in scenes]


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] not in ("check", "anchors", "jobs"):
        print(__doc__)
        return 2
    bible, errors = load(Path(argv[1]))
    for e in errors:
        print("ERROR:", e, file=sys.stderr)
    if errors:
        return 1
    if argv[0] == "check":
        print(f"{len(bible.characters)} characters, {sum(1 for c in bible.characters.values() if c.refs)} with a reference picture")
        return 0
    out_dir = Path(argv[-1])
    try:
        jobs = (anchor_jobs(bible, out_dir) if argv[0] == "anchors"
                else scene_jobs(bible, json.loads(Path(argv[2]).read_text(encoding="utf-8")), out_dir, Path(argv[1]).parent))
    except ValueError as error:
        print("ERROR:", error, file=sys.stderr)
        return 1
    print(json.dumps(jobs, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main(sys.argv[1:]))
