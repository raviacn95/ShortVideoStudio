from __future__ import annotations

from typing import Any

_DRIFT = {"zoom": 0.05, "sway": 4, "sky_shift": 18, "ground_shift": 10}


def word_offset(words: list[dict[str, Any]], beat_start: float, beat_end: float, needle: str) -> float | None:
    key = "".join(ch for ch in needle.lower() if ch.isalpha())
    if not key:
        return None
    for item in words:
        token = "".join(ch for ch in str(item.get("word") or "").lower() if ch.isalpha())
        spoken = float(item.get("start") or 0)
        if token == key and beat_start - 0.05 <= spoken <= beat_end + 0.05:
            return max(0.0, spoken - beat_start)
    return None


def motion_for(beat: dict[str, Any], options: dict[str, Any]) -> dict[str, Any]:
    presets = options.get("motion_presets") or {}
    roles = options.get("role_motion") or {}
    raw = beat.get("motion")
    spec = raw if isinstance(raw, dict) else None
    name = str((spec or {}).get("name") or (spec or {}).get("type") or raw or roles.get(str(beat.get("role") or "")) or options.get("default_motion") or "drift")
    preset = dict(presets.get(name) or presets.get("drift") or _DRIFT)
    preset["name"] = name
    if spec:
        preset["spec"] = spec
    return preset


def mix_levels(options: dict[str, Any]) -> dict[str, float | bool]:
    mix = options.get("mix") or {}
    narration = float(mix.get("narration_lufs", options.get("lufs", -14)))
    music_lufs = float(mix.get("music_lufs", -20))
    effects_lufs = float(mix.get("effects_lufs", -18))
    duck_db = float(mix.get("duck_db", -22))
    effects_floor = float(mix.get("effects_floor_db", -24))
    ducked = bool(mix.get("duck", True))
    music_db = duck_db if ducked else music_lufs - narration
    effects_db = min(effects_lufs - narration, effects_floor)
    return {
        "narration_lufs": narration,
        "music_db": music_db,
        "effects_db": effects_db,
        "duck": ducked,
    }


def contrast_ratio(foreground: str, background: str) -> float:
    def channel(value: int) -> float:
        s = value / 255
        return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4

    def luminance(color: str) -> float:
        hex_color = color.lstrip("#")
        red, green, blue = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
        return 0.2126 * channel(red) + 0.7152 * channel(green) + 0.0722 * channel(blue)

    lighter = max(luminance(foreground), luminance(background))
    darker = min(luminance(foreground), luminance(background))
    return (lighter + 0.05) / (darker + 0.05)
