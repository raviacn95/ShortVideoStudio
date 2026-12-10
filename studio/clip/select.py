"""Pick short candidate windows from a long source.

The keep-above-threshold, fill-to-min, cap-at-max rule is AutoClip's
(zhouxiaoka/autoclip, MIT, pin 2c5374402bfbcf3fd38147147879c1daccd2e479).
Window lengths follow our 15-60s reel contract, not AutoClip's podcast tiers.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

PIN = "2c5374402bfbcf3fd38147147879c1daccd2e479"
MIN_REEL_S = 15.0
MAX_REEL_S = 60.0


def profile_for(total_sec: float) -> dict[str, Any]:
    total = max(0.0, float(total_sec))
    if total < 8 * 60:
        tier, keep, cap = "short", 1, 3
    elif total < 30 * 60:
        tier, keep, cap = "medium", 2, 6
    else:
        tier, keep, cap = "long", 3, 8
    return {
        "tier": tier,
        "total_sec": total,
        "min_s": MIN_REEL_S,
        "max_s": MAX_REEL_S,
        "target": (20.0, 45.0),
        "min_keep": keep,
        "max_clips": cap,
        "pin": PIN,
    }


def select_clips(
    scored: list[dict[str, Any]],
    threshold: float = 0.7,
    *,
    min_keep: int = 1,
    max_clips: int = 6,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    ranked = sorted(scored, key=lambda row: float(row.get("final_score") or 0), reverse=True)
    chosen = [dict(row, selected_by="threshold") for row in ranked if float(row.get("final_score") or 0) >= threshold]
    fallback = 0
    if len(chosen) < min_keep:
        chosen_ids = {row.get("id") for row in chosen}
        for row in ranked:
            if len(chosen) >= min_keep:
                break
            if row.get("id") in chosen_ids:
                continue
            chosen.append(dict(row, selected_by="fallback"))
            fallback += 1
    truncated = max(0, len(chosen) - max_clips)
    if truncated:
        chosen = sorted(chosen, key=lambda row: float(row.get("final_score") or 0), reverse=True)[:max_clips]
    chosen.sort(key=lambda row: float(row.get("start_s") or 0))
    info = {
        "candidates": len(scored),
        "selected": len(chosen),
        "fallback_selected": fallback,
        "truncated": truncated,
    }
    return chosen, info


def windows(total_sec: float) -> list[dict[str, Any]]:
    profile = profile_for(total_sec)
    lo, hi = profile["target"]
    length = (lo + hi) / 2
    if total_sec < MIN_REEL_S:
        return []
    if total_sec <= MAX_REEL_S:
        spans = [(0.0, total_sec)]
    else:
        spans = []
        start = 0.0
        while start + lo <= total_sec and len(spans) < profile["max_clips"] * 2:
            spans.append((start, min(total_sec, start + length)))
            start += length
    rows = []
    for index, (start, end) in enumerate(spans, start=1):
        dur = end - start
        score = 0.9 if lo <= dur <= hi else 0.55
        if start < total_sec * 0.15:
            score = min(1.0, score + 0.1)
        rows.append({
            "id": index,
            "start_s": round(start, 2),
            "end_s": round(end, 2),
            "final_score": round(score, 2),
            "outline": f"{start:.0f}s-{end:.0f}s",
        })
    return rows


def _duration(path: Path) -> float:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe missing")
    out = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        check=True, capture_output=True, text=True,
    )
    return float(out.stdout.strip())


def clip_candidates(source: Path, dest: Path) -> dict[str, Any]:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not source.is_file():
        payload = {"skipped": True, "reason": "missing source", "pin": PIN}
        dest.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return payload
    try:
        total = _duration(source)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        payload = {"skipped": True, "reason": type(exc).__name__, "pin": PIN}
        dest.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return payload
    profile = profile_for(total)
    chosen, info = select_clips(windows(total), min_keep=profile["min_keep"], max_clips=profile["max_clips"])
    payload = {"skipped": False, "source": source.name, "profile": profile, "selected": chosen, **info}
    dest.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload
