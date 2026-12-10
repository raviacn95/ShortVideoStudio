"""Retention gates. The model may write; these checks decide what can render."""
from __future__ import annotations

import re
from typing import Any

BANNED = (
    "did you know",
    "in this video",
    "let's dive",
    "lets dive",
    "stay tuned",
    "like and subscribe",
    "don't forget to",
    "link in bio",
    "comment below",
    "follow for more",
    "day 1",
    "day one of",
)
ABSTRACT = (
    "significantly",
    "infrastructure",
    "utilize",
    "subsequently",
    "furthermore",
    "consequently",
    "numerous",
    "implementation",
    "additionally",
    "in conclusion",
    "moreover",
    "facilitate",
)
_STOP = {
    "that", "this", "with", "from", "they", "then", "than", "there", "their",
    "what", "when", "have", "were", "your", "about", "into", "just", "like",
}
TENSION = {
    "hook": 55,
    "tension": 40,
    "open_loop": 40,
    "shift": 65,
    "escalation": 85,
    "payoff": 100,
    "cta": 75,
    "loop": 75,
}
# Leading silence before a beat. Second tension is the mid-video shift.
_GAPS = {"hook": 0.0, "tension": 0.10, "open_loop": 0.10, "shift": 0.28, "escalation": 0.12, "payoff": 0.32, "cta": 0.18, "loop": 0.18}
INTERRUPTS = ("map", "aerial", "detail", "text-punch")
_CYCLE = ("close", "wide", "detail", "medium", "aerial", "text-punch")
_MODIFIER = {
    "wide": "wide shot",
    "medium": "medium shot",
    "close": "close up",
    "detail": "macro detail",
    "map": "map",
    "aerial": "aerial drone",
    "text-punch": "dark background",
}
PLAN_KEYS = ("hook", "open_loop", "surprise_moment", "mid_rehook", "payoff", "loop_line")


def wc(text: str) -> int:
    return len(text.split())


def beat_gap(role: str, seen: int) -> float:
    if role == "tension" and seen >= 1:
        return _GAPS["shift"]
    return _GAPS.get(role, 0.10)


def tension_for(role: str, seen: int) -> int:
    if role == "tension" and seen >= 1:
        return TENSION["shift"]
    return TENSION.get(role, 60)


def std(values: list[float]) -> float:
    if not values:
        return 0.0
    mean = sum(values) / len(values)
    return (sum((v - mean) ** 2 for v in values) / len(values)) ** 0.5


def gate_a(plan: dict[str, Any], *, hook_max: int = 9, topic: str = "") -> list[str]:
    issues: list[str] = []
    for key in PLAN_KEYS:
        value = plan.get(key)
        if not isinstance(value, str) or len(value.strip()) < 3:
            issues.append(f"missing {key}")
    if issues:
        return issues
    hook = str(plan["hook"]).strip()
    if wc(hook) > hook_max:
        issues.append(f"hook has {wc(hook)} words (max {hook_max})")
    low = hook.lower()
    if any(phrase in low for phrase in BANNED):
        issues.append("hook uses a banned phrase")
    if low in str(plan["payoff"]).lower():
        issues.append("hook leaks the payoff")
    keys = [word.lower() for word in topic.split() if len(word) > 3]
    if keys and not any(word in low for word in keys):
        issues.append("hook must name the topic")
    return issues


def sentences_of(script: dict[str, Any]) -> list[str]:
    text = " ".join(str(beat.get("line") or "") for beat in script.get("beats") or [])
    return [part.strip() for part in re.split(r"(?<=[.!?।])\s+", text.strip()) if part.strip()]  # । = Hindi danda


def _content(text: str) -> list[str]:
    words = re.sub(r"[^a-z0-9\s]", "", text.lower()).split()
    return [word for word in words if len(word) >= 4 and word not in _STOP]


def _stems(text: str) -> list[str]:
    return [word[:4] for word in _content(text)]


def gate_b(
    script: dict[str, Any],
    *,
    min_words: int = 0,
    max_words: int = 110,
    max_sentence: int = 12,
    max_first: int = 9,
) -> list[str]:
    """Spoken-script gate.

    min_words defaults to 0. The story stage reaches 60 by adding beats, not by
    stretching a scene past scene_max_s.
    """
    issues: list[str] = []
    beats = list(script.get("beats") or [])
    if any(not str(beat.get("line") or "").strip() for beat in beats):
        return ["every beat needs a line"]
    spoken = sentences_of(script)
    if not spoken:
        return ["script has no sentences"]
    total = sum(wc(line) for line in spoken)
    if total < min_words or total > max_words:
        issues.append(f"script is {total} words (need {min_words}-{max_words})")
    if wc(spoken[0]) > max_first:
        issues.append(f"first sentence > {max_first} words")
    for index, line in enumerate(spoken, 1):
        if wc(line) > max_sentence:
            issues.append(f"sentence {index} has {wc(line)} words (max {max_sentence})")
    blob = " ".join(spoken).lower()
    for phrase in BANNED:
        if phrase in blob:
            issues.append(f"banned phrase: {phrase}")
    for phrase in ABSTRACT:
        if phrase in blob:
            issues.append(f"too formal: {phrase}")
    roles = [str(beat.get("role") or "") for beat in beats]
    if "escalation" in roles:
        idx = roles.index("escalation")
        before = sum(wc(str(beat.get("line") or "")) for beat in beats[:idx])
        ratio = before / total if total else 0.0
        if ratio < 0.35 or ratio > 0.70:
            issues.append(f"escalation starts at {ratio * 100:.0f}% (need 35-70%)")
    first = set(_stems(spoken[0]))
    last_words = _stems(spoken[-1])
    echo = any(word in first for word in last_words)
    visual = "opening shot" in str(beats[-1].get("visual_prompt") or "").lower() if beats else False
    if not echo and not visual:
        issues.append("last line must echo a content word from the first line (loop)")
    return issues


def gate_c(shots: list[dict[str, Any]], *, hard_max: float = 5.0, interrupt_every: float = 8.0) -> list[str]:
    issues: list[str] = []
    if len(shots) < 4:
        return ["need at least 4 shots"]
    for index in range(2, len(shots)):
        kind = shots[index]["type"]
        if kind == shots[index - 1]["type"] == shots[index - 2]["type"]:
            issues.append(f"3 identical shot types at {index - 2}-{index}")
    if len({shot["type"] for shot in shots}) < min(4, len(shots)):
        issues.append("fewer than 4 distinct shot types")
    for shot in shots:
        if float(shot["end"]) - float(shot["start"]) > hard_max:
            issues.append(f"shot {shot['id']} longer than {hard_max}s")
    last_interrupt = 0.0
    for shot in shots:
        if shot["type"] in INTERRUPTS or shot.get("interrupt"):
            last_interrupt = float(shot["start"])
        elif float(shot["end"]) - last_interrupt > interrupt_every + 2:
            issues.append(f"no pattern interrupt for >{interrupt_every:.0f}s before {float(shot['end']):.1f}s")
            last_interrupt = float(shot["end"])
    curve = [float(shot["tension"]) for shot in shots]
    if std(curve) < 12:
        issues.append("tension curve too flat")
    if curve[-1] >= max(curve):
        issues.append("final tension must end below peak")
    return issues


def gate_d(shots: list[dict[str, Any]], exists: Any) -> dict[str, list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    seen: set[str] = set()
    for shot in shots:
        asset = shot.get("asset") or {}
        path = str(asset.get("path") or "")
        if not path or not exists(path):
            errors.append(f"shot {shot.get('id')} has no asset")
            continue
        if asset.get("source") == "procedural":
            warnings.append(f"shot {shot.get('id')} fell back to procedural background")
        if shot.get("loop") or asset.get("source") == "procedural":
            continue
        clip_id = str(asset.get("id") or path)
        if clip_id in seen:
            errors.append(f"shot {shot.get('id')} reuses clip {clip_id}")
        seen.add(clip_id)
    return {"errors": errors, "warnings": warnings}


def _plans(topic: str, hooks: list[dict[str, Any]], beats: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_role: dict[str, list[str]] = {}
    for beat in beats:
        by_role.setdefault(str(beat.get("role") or ""), []).append(str(beat.get("line") or ""))
    body = {
        "open_loop": (by_role.get("tension") or [f"The snag in {topic} is still there."])[0],
        "surprise_moment": (by_role.get("tension") or ["The usual fix makes it worse."])[-1],
        "mid_rehook": (by_role.get("escalation") or [f"What if one piece of {topic} is the snag?"])[0],
        "payoff": (by_role.get("payoff") or [f"That is the fix for {topic}."])[0],
        "loop_line": (by_role.get("cta") or ["Watch it once more."])[0],
    }
    noun = " ".join(topic.split()[:4]) or "this"
    extras = [
        {"text": f"See {noun} clearly.", "score": 4},
        {"text": f"Watch {noun} once.", "score": 4},
    ]
    plans = []
    for hook in [*hooks, *extras]:
        plans.append({"hook": str(hook["text"]), "score": int(hook.get("score") or 0), **body})
    return plans[:5]


def _shots(beats: list[dict[str, Any]]) -> list[dict[str, Any]]:
    shots = []
    cursor = 0.0
    seen: dict[str, int] = {}
    for index, beat in enumerate(beats):
        role = str(beat.get("role") or "")
        dur = float(beat.get("duration") or 0)
        kind = _CYCLE[index % len(_CYCLE)]
        if index == len(beats) - 1 and len(beats) >= 4:
            kind = _CYCLE[0]
        line = str(beat.get("line") or "")
        words = re.findall(r"[A-Za-z']{5,}", line)
        punch = {"text": max(words, key=len).upper(), "at": 0.2} if kind == "text-punch" and words else None
        base = " ".join(str(beat.get("visual_query") or beat.get("visual_prompt") or line).split())
        shots.append({
            "id": int(beat.get("id", index)),
            "start": round(cursor, 3),
            "end": round(cursor + dur, 3),
            "type": kind,
            "tension": tension_for(role, seen.get(role, 0)),
            "zoom_dir": 1 if index % 2 == 0 else -1,
            "loop": index == len(beats) - 1 and len(beats) >= 4,
            "queries": [base, f"{base} {_MODIFIER.get(kind, 'shot')}", f"{base} vertical"],
            "punch": punch,
            # writer beats with a sound hit, a HUD callout or a mid-line cut already break the pattern
            "interrupt": bool(beat.get("sfx") or beat.get("callout") or beat.get("ai_prompt_b")),
        })
        seen[role] = seen.get(role, 0) + 1
        cursor += dur
    if len(beats) >= 4:
        first_type = shots[0]["type"]
        last = shots[-1]
        if not (shots[-2]["type"] == first_type and shots[-3]["type"] == first_type):
            last["type"] = first_type
        last["loop"] = True
    return shots


def apply_retention(script: dict[str, Any], topic: str, *, hook_max: int = 9) -> list[str]:
    beats = list(script.get("beats") or [])
    hooks = list(script.get("hook_variants") or [])
    if not beats or not hooks:
        return ["retention plan needs hooks and beats"]
    valid = [plan for plan in _plans(topic, hooks, beats) if not gate_a(plan, hook_max=hook_max, topic=topic)]
    if not valid:
        return ["retention plan failed gate A"]
    best = max(valid, key=lambda plan: int(plan["score"]))
    script["retention"] = {key: best[key] for key in PLAN_KEYS}
    script["retention_candidates"] = len(hooks) + 2
    shots = _shots(beats)
    issues = gate_c(shots)
    if issues:
        return issues
    for beat, shot in zip(beats, shots, strict=True):
        beat["shot_type"] = shot["type"]
        beat["tension"] = shot["tension"]
        beat["zoom_dir"] = shot["zoom_dir"]
        beat["loop"] = shot["loop"]
        beat["queries"] = shot["queries"]
        if shot["punch"]:
            beat["punch"] = shot["punch"]
        else:
            beat.pop("punch", None)
    issues = gate_b(script, max_first=min(hook_max, 12))
    return issues
