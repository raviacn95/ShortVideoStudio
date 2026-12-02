from __future__ import annotations

from typing import Any


def review(board: dict[str, Any], duration: float, lufs: float, speech_start: float = 0.0) -> list[str]:
    issues: list[str] = []
    if not 15 <= duration <= 60:
        issues.append("duration")
    if abs(lufs - (-14)) > 1.5:
        issues.append("loudness")
    if speech_start > 0.5:
        issues.append("speech_start")
    for scene in board.get("scenes") or []:
        text = str(scene.get("on_screen") or "")
        if len(text.split()) > 3 or len(text) > 22:
            issues.append(f"overflow:{scene.get('id')}")
    return issues
