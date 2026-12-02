from __future__ import annotations

from typing import Any


def score(row: dict[str, Any], weights: dict[str, float], duration: float) -> float | None:
    followers = row.get("followers")
    if not followers:
        return None
    watch = float(row.get("avg_watch_time") or 0)
    base = max(float(duration or 0), 1.0)
    parts = {
        "avg_watch_time": watch / base,
        "shares": float(row.get("shares") or 0) / followers,
        "saves": float(row.get("saves") or 0) / followers,
        "reach": float(row.get("reach") or 0) / followers,
        "likes": float(row.get("likes") or 0) / followers,
    }
    return sum(float(weights.get(name, 0)) * value for name, value in parts.items())
