from __future__ import annotations

from typing import Any

REQUIRED = ("hook", "beats", "twist", "payoff", "cta", "caption", "hashtags", "cover_text")
BEAT_KEYS = ("line", "visual_prompt", "camera", "duration", "emotion")


class ScriptError(ValueError):
    pass


def validate_script(data: dict[str, Any], min_s: float, max_s: float, scene_min: float, scene_max: float, hook_max_words: int) -> None:
    missing = [k for k in REQUIRED if k not in data]
    if missing:
        raise ScriptError(f"script.json missing: {', '.join(missing)}")
    beats = data["beats"]
    if not isinstance(beats, list) or len(beats) < 5:
        raise ScriptError("beats must have at least 5 scenes")
    total = 0.0
    for i, beat in enumerate(beats):
        miss = [k for k in BEAT_KEYS if k not in beat]
        if miss:
            raise ScriptError(f"beats[{i}] missing: {', '.join(miss)}")
        dur = float(beat["duration"])
        if not scene_min - 1e-6 <= dur <= scene_max + 1e-6:
            raise ScriptError(f"beats[{i}] duration {dur}s outside {scene_min}-{scene_max}")
        total += dur
    if not min_s <= total <= max_s:
        raise ScriptError(f"total {total:.2f}s outside {min_s}-{max_s}")
    hook_text = data["hook"]["text"] if isinstance(data["hook"], dict) else str(data["hook"])
    nwords = len(hook_text.split())
    if nwords > hook_max_words:
        raise ScriptError(f"hook has {nwords} words, max {hook_max_words}")
    if not data.get("disclosure"):
        raise ScriptError("disclosure required")
