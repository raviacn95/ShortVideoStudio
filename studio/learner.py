"""Process memory. Each render leaves a note; the next render reads the rules."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MEMORY = ROOT / "jobs" / "learner" / "memory.json"

# shortcut: ratios are px/second, not px/frame, or a 60s shot flies off screen.
SEED: dict[str, Any] = {
    "one_world": True,
    "parallax_px_per_sec": [8, 4, 1],
    "transition": "camera_continue",
    "whoosh_on_cut": False,
    "chain": ["feet", "ripple", "basket", "diya", "reflection", "night", "sunrise"],
}


def _load() -> dict[str, Any]:
    if not MEMORY.is_file():
        return {"rules": dict(SEED), "runs": []}
    data = json.loads(MEMORY.read_text(encoding="utf-8"))
    data.setdefault("rules", dict(SEED))
    data.setdefault("runs", [])
    return data


def _save(data: dict[str, Any]) -> None:
    MEMORY.parent.mkdir(parents=True, exist_ok=True)
    MEMORY.write_text(json.dumps(data, indent=2), encoding="utf-8")


def guide() -> dict[str, Any]:
    rules = dict(SEED)
    rules.update(_load().get("rules") or {})
    for run in _load()["runs"]:
        if run.get("fault") == "separate_photos":
            rules["one_world"] = True
            rules["whoosh_on_cut"] = False
            rules["transition"] = "camera_continue"
        if run.get("fault") == "drawn_figure":
            rules["one_world"] = False
            rules["source"] = "photoreal"
            rules["shots"] = 9
            rules["min_edge"] = 1080
    return rules


def record(job: str, report: dict[str, Any]) -> dict[str, Any]:
    data = _load()
    data["runs"].append({"job": job, **report})
    data["runs"] = data["runs"][-40:]
    rules = dict(SEED)
    rules.update(data.get("rules") or {})
    if any(run.get("fault") == "separate_photos" for run in data["runs"]):
        rules["one_world"] = True
        rules["whoosh_on_cut"] = False
        rules["transition"] = "camera_continue"
    if report.get("continuity") == "one_world":
        rules["one_world"] = True
        rules["last_good"] = job
    if report.get("fault") == "drawn_figure" or report.get("source") == "photoreal":
        rules["one_world"] = False
        rules["source"] = "photoreal"
        rules["shots"] = 9
        rules["min_edge"] = 1080
        rules["last_good"] = job
    data["rules"] = rules
    _save(data)
    return rules
