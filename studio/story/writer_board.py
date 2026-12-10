"""Writer boards: one object per beat, any length from 9 to 12 lines.

Preferred format (atomic beats, so adding or removing a beat never shifts indexes):

    {"topic": "...", "model": "...", "hooks": ["...", "...", "..."],
     "beats": [{"line": "...", "visual": "stock search", "image": "prompt" | ["shot a", "shot b"],
                "callout": "0.2s DELAY", "pause_s": 0.4, "sfx": "boom", "lighting": "sunset",
                "metaphor": true}, ...]}

The older parallel-array format (lines / visuals / ai_images / callouts / pauses) still loads.
The beat count comes from the writer, not from a template: no filler lines are ever added.
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from typing import Any

WRITER_LINES = (9, 12)
SFX_KINDS = frozenset({"boom", "whoosh", "riser", "comic", "sparkle", "heartbeat", "laugh", "tick", "shimmer", "bubbles"})
LIGHTING = frozenset({"noon", "sunset", "tungsten", "moon", "crisis", "cold", "gold", "natural"})


def normalize(data: dict[str, Any]) -> dict[str, Any]:
    """Atomic beats -> the parallel maps the story stage reads. Parallel input passes through."""
    beats = data.get("beats")
    if not isinstance(beats, list):
        return data
    out: dict[str, Any] = {k: v for k, v in data.items() if k != "beats"}
    out["lines"] = [str(b.get("line") or "") for b in beats]
    out["visuals"] = [str(b.get("visual") or b.get("line") or "") for b in beats]
    maps = {"ai_images": "image", "callouts": "callout", "pauses": "pause_s", "sfx": "sfx", "lighting": "lighting"}
    for target, key in maps.items():
        found = {str(i): b[key] for i, b in enumerate(beats) if isinstance(b, dict) and b.get(key) not in (None, "", [])}
        if found:
            out[target] = found
    out["metaphors"] = [i for i, b in enumerate(beats) if isinstance(b, dict) and b.get("metaphor")]
    return out


def load(path: str | Path) -> dict[str, Any]:
    return normalize(json.loads(Path(path).read_text(encoding="utf-8")))


def writer_count() -> int | None:
    """Line count of the STUDIO_WRITER_FILE storyboard, when one is set and in range."""
    path = os.environ.get("STUDIO_WRITER_FILE")
    if not path or not Path(path).is_file():
        return None
    n = len(load(path).get("lines") or [])
    return n if WRITER_LINES[0] <= n <= WRITER_LINES[1] else None


def extras(data: dict[str, Any], count: int) -> dict[str, dict[int, str]]:
    """Per-beat sfx and lighting overrides, validated against the known kinds."""
    out: dict[str, dict[int, str]] = {}
    for key, allowed in (("sfx", SFX_KINDS), ("lighting", LIGHTING)):
        raw = data.get(key) if isinstance(data.get(key), dict) else {}
        picked = {int(k): str(v) for k, v in raw.items() if str(k).isdigit() and int(k) < count and str(v) in allowed}
        if picked:
            out[key] = picked
    return out


def roles_for(n: int) -> list[str]:
    """hook, tension x a, escalation x b, payoff, cta for n beats (n >= 4)."""
    middle = max(0, n - 3)
    tension = middle // 2
    return ["hook", *["tension"] * tension, *["escalation"] * (middle - tension), "payoff", "cta"]


def resize(beats: list[dict[str, Any]], n: int) -> list[dict[str, Any]]:
    """n beats with the template's per-role fields (camera, prompt, emotion) and fresh ids."""
    protos: dict[str, dict[str, Any]] = {}
    for beat in beats:
        protos.setdefault(str(beat.get("role")), beat)
    fallback = beats[len(beats) // 2]
    out = []
    for i, role in enumerate(roles_for(n)):
        beat = copy.deepcopy(protos.get(role) or fallback)
        beat.update({"id": i, "role": role})
        out.append(beat)
    return out
