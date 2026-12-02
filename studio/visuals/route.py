from __future__ import annotations

from typing import Any


def scene_provider(beat: dict[str, Any], options: dict[str, Any], default: str) -> str:
    table = options.get("scene_providers") or {}
    sid = str(int(beat.get("id", 0)))
    picked = beat.get("visual_provider") or table.get(sid) or table.get(int(sid)) or default
    return str(picked)


def hard_stop(error: str) -> bool:
    low = error.lower()
    return "not called" in low or "is missing" in low or "were not called" in low


def quota_exhausted(error: str) -> bool:
    low = error.lower()
    return any(token in low for token in ("limit: 0", "free tier", "balance not enough", "quota"))
