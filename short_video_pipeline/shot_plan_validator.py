"""
shot_plan_validator.py — 78-Second Beat Map Builder & Pre-Render Mix Validator
==============================================================================
Enforces the 78-second frame spec (16-35 visual units, 2-5s/unit):
- 10-25 unique public_domain/cc0 photos (never > 3 in a row)
- 8-10 generated motion graphics (never mislabeled as licensed footage)
- Total duration 74-82s
- Every unit duration 1.2-5.0s (project pacing limit)
Refuses to render if validate_mix(plan) returns any errors.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List


def validate_mix(
    plan: List[Dict],
    allow_procedural_floor: bool = False,
    min_duration: float = 74.0,
    max_duration: float = 82.0,
) -> List[str]:
    """plan = list of dicts: {type, src, dur, license, beat}"""
    errs: List[str] = []
    if not plan:
        return ["empty shot plan"]

    photos = {s["src"] for s in plan if s["type"] == "photo"}
    n = lambda t: sum(1 for s in plan if s["type"] == t)
    total = sum(s["dur"] for s in plan)

    if not allow_procedural_floor:
        if not 10 <= len(photos) <= 25:
            errs.append(f"unique photos={len(photos)} (need 10-25)")
        if not 8 <= n("graphic") <= 10:
            errs.append(f"motion graphics={n('graphic')} (need 8-10)")
    else:
        if n("graphic") < 8:
            errs.append(f"procedural floor requires >= 8 motion graphics (got {n('graphic')})")

    if not min_duration <= total <= max_duration:
        errs.append(f"duration={total:.1f}s (need {min_duration:.0f}-{max_duration:.0f}s)")
    if plan[0]["type"] not in ("graphic", "photo", "video_clip"):
        errs.append("invalid opening visual type")

    run = 0
    for s in plan:
        run = run + 1 if s["type"] == "photo" else 0
        if run > 3:
            errs.append("more than 3 photos in a row")
            break

    for s in plan:
        if s["type"] not in ("photo", "graphic", "video_clip"):
            errs.append(f"unknown visual type: {s['type']} ({s['src']})")
            break
        if s["type"] == "graphic" and s.get("license") != "procedural":
            errs.append(f"generated graphic must be labeled procedural: {s['src']}")
            break
        if s["type"] in ("photo", "video_clip"):
            lic = s.get("license")
            if lic not in ("public_domain", "cc0", "cc_by", "press_editorial", "mixkit_free"):
                errs.append(f"license issue: {s['src']}")
                break
            if lic in ("cc_by", "press_editorial") and not str(s.get("attribution", "")).strip():
                errs.append(f"{lic} requires attribution: {s['src']}")
                break
        if not 1.0 <= s["dur"] <= 5.0:
            errs.append(f"bad duration: {s['src']} ({s['dur']}s)")
            break

    return errs


def build_78s_shot_plan(
    photos: List[Dict],   # [{"src": ..., "license": "public_domain"}]
    graphics: List[Dict], # [{"src": ..., "license": "procedural"}]
    out_json: Path | None = None,
    allow_procedural_floor: bool = False,
) -> List[Dict]:
    """
    Constructs a 78-second interleaved 5-beat shot_plan.json that strictly passes
    validate_mix():
    - Opens on a generated motion graphic
    - Never > 3 consecutive photos
    - Exact 78.0s total duration (1.2-5.0s per unit)
    """
    if not allow_procedural_floor and (len(photos) < 10 or len(graphics) < 8):
        raise ValueError(
            f"Insufficient assets for 78s beat map: photos={len(photos)}/10+, motion_graphics={len(graphics)}/8"
        )

    use_photos = photos[:17]
    non_photos: List[Dict] = []
    for graphic in graphics:
        non_photos.append({"type": "graphic", "src": graphic["src"], "license": graphic["license"]})

    if allow_procedural_floor:
        # Reuse generated graphics only when photo coverage is low.
        idx_extra = 0
        while len(non_photos) + len(use_photos) < 16:
            pick = graphics[idx_extra % len(graphics)]
            non_photos.append({
                "type": "graphic",
                "src": pick["src"],
                "license": "procedural",
            })
            idx_extra += 1
    else:
        non_photos = non_photos[:8]

    gaps = len(non_photos)
    per_gap = [len(use_photos) // gaps + (1 if i < len(use_photos) % gaps else 0) for i in range(gaps)]

    plan: List[Dict] = []
    p_idx = 0
    beats = ["hook", "setup", "tension", "turn", "payoff_loop"]
    for g_idx, np_item in enumerate(non_photos):
        beat = beats[min(4, int((g_idx / max(1, gaps)) * 5))]
        plan.append({"type": np_item["type"], "src": np_item["src"], "dur": 4.5, "license": np_item["license"], "beat": beat})
        for _ in range(per_gap[g_idx]):
            ph = use_photos[p_idx]
            p_idx += 1
            entry = {"type": "photo", "src": ph["src"], "dur": 2.5, "license": ph["license"], "beat": beat}
            if ph.get("attribution"):
                entry["attribution"] = ph["attribution"]
            if ph.get("meta_license"):
                entry["meta_license"] = ph["meta_license"]
            plan.append(entry)

    # Even pacing keeps every unit under the project's 5-second cut limit.
    base_duration = round(78.0 / len(plan), 2)
    for s in plan:
        s["dur"] = base_duration
    # Distribute the centisecond rounding residual without exceeding 5 seconds.
    diff = round(78.0 - sum(s["dur"] for s in plan), 2)
    step = 0.25 if diff > 0 else -0.25
    safety = 0
    while abs(diff) >= 0.25 and safety < 200:
        for s in plan:
            if abs(diff) < 0.25:
                break
            if 1.2 <= s["dur"] + step <= 5.0:
                s["dur"] = round(s["dur"] + step, 2)
                diff = round(diff - step, 2)
        safety += 1
    if abs(diff) > 0:
        plan[-1]["dur"] = round(plan[-1]["dur"] + diff, 2)

    errs = validate_mix(plan, allow_procedural_floor=allow_procedural_floor)
    if errs:
        raise ValueError(f"Shot plan failed validate_mix: {errs}")

    if out_json:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(plan, indent=2), encoding="utf-8")

    return plan
