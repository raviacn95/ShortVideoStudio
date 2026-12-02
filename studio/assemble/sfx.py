"""Procedural SFX assets and beat-driven cue times."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any

from studio.story.retention import INTERRUPTS


def ensure_sfx(root: Path) -> Path:
    dest = root / "assets" / "sfx"
    script = root / "scripts" / "sfx_gen.py"
    if script.is_file():
        subprocess.run([sys.executable, str(script), str(dest)], check=False, cwd=str(root))
    dest.mkdir(parents=True, exist_ok=True)
    return dest


def semantic_cuts(
    beats: list[dict[str, Any]],
    durs: list[float],
    fade: float,
) -> tuple[list[float], list[float], list[float]]:
    """Whoosh on interrupts / tension shifts; riser into escalation; boom on payoff."""
    if len(durs) < 2:
        return [], [], []
    whoosh: list[float] = []
    riser: list[float] = []
    boom: list[float] = []
    offset = durs[0] - fade
    for i in range(1, len(beats)):
        t = round(max(0.0, offset), 3)
        prev, cur = beats[i - 1], beats[i]
        pr = str(prev.get("role") or "")
        cr = str(cur.get("role") or "")
        ct = str(cur.get("shot_type") or "")
        tension = int(cur.get("tension") or 0)
        if cr == "payoff" and pr != "payoff":
            boom.append(round(max(0.0, t - 0.04), 3))
        if cr == "escalation" and pr != "escalation":
            riser.append(round(max(0.0, t - 0.45), 3))
        if ct in INTERRUPTS or (pr != cr and tension >= 85):
            whoosh.append(round(max(0.0, t - 0.12), 3))
        offset += durs[i] - fade
    return whoosh, riser, boom