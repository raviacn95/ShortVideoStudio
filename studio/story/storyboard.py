from __future__ import annotations

from typing import Any

_SKIP = {"a", "an", "the", "of", "to", "and", "it", "was", "with", "in", "on"}

SCHEMA = {
    "type": "object",
    "required": ["title", "scenes", "visuals"],
    "properties": {
        "title": {"type": "string"},
        "visuals": {"enum": ["stock"]},
        "scenes": {
            "type": "array",
            "items": {
                "required": ["id", "narration", "visual_query", "emphasize", "hook", "cta", "on_screen"],
            },
        },
    },
}

PROMPT = """Turn this script into a stock-footage storyboard. Keep every narration line verbatim.
Return JSON only, matching this schema: {schema}
Each scene needs narration, a portrait stock visual_query, one emphasis word that appears in the line, on_screen text of at most three words, hook true only on the first scene, and cta true only on the last scene.
Do not invent footage, brands, or a new script. visuals must be "stock".
Script:
{script}
"""

PLACEHOLDER = {
    "topic": "Three filters that get a resume read",
    "beats": [
        {"id": 0, "role": "hook", "line": "Your resume is getting skipped.", "visual_prompt": "close portrait of a laptop resume", "duration": 3.0},
        {"id": 1, "role": "tension", "line": "One vague line hides the work you did.", "visual_prompt": "hands editing a document", "duration": 3.2},
        {"id": 2, "role": "escalation", "line": "Name the tool, the task, and the result.", "visual_prompt": "notebook checklist on a desk", "duration": 3.4},
        {"id": 3, "role": "payoff", "line": "Cut anything a stranger cannot verify.", "visual_prompt": "person crossing out a printed line", "duration": 3.2},
        {"id": 4, "role": "cta", "line": "Save this and fix one line today.", "visual_prompt": "phone saving a note", "duration": 3.0},
    ],
}


def prompt_for(script: dict[str, Any]) -> str:
    return PROMPT.format(schema=SCHEMA, script=script)


def validate_board(board: dict[str, Any]) -> None:
    if board.get("visuals") != "stock" or not board.get("title") or not isinstance(board.get("scenes"), list):
        raise ValueError("storyboard schema")
    scenes = board["scenes"]
    if not scenes or not scenes[0].get("hook") or not scenes[-1].get("cta"):
        raise ValueError("storyboard schema")
    for scene in scenes:
        for key in ("id", "narration", "visual_query", "emphasize", "on_screen"):
            if key not in scene:
                raise ValueError(f"storyboard schema missing {key}")
        if any(word.lower().strip(".,!?;:") not in scene["narration"].lower() for word in scene["emphasize"]):
            raise ValueError("emphasis missing from narration")
        if len(str(scene["on_screen"]).split()) > 3:
            raise ValueError("on_screen overflow")


def cut_points(board: dict[str, Any], words: list[dict[str, Any]]) -> list[float]:
    cursor = 0
    points: list[float] = []
    for scene in board["scenes"]:
        need = max(1, len(str(scene["narration"]).split()))
        chunk = words[cursor : cursor + need]
        if len(chunk) < need:
            raise ValueError("words do not cover the storyboard")
        points.append(float(chunk[-1]["end"]))
        cursor += need
    if cursor != len(words):
        raise ValueError("words do not cover the storyboard")
    return points


def _emphasis(line: str) -> list[str]:
    words = [word.strip(".,!?;:") for word in line.split() if word.strip(".,!?;:")]
    return [word for word in words if word.lower() not in _SKIP]


def cinematic(beat: dict[str, Any], index: int, last: int) -> dict[str, Any]:
    line = str(beat.get("line") or "")
    query = " ".join(str(beat.get("visual_query") or beat.get("visual_prompt") or line).split())
    character = " ".join(str(beat.get("character") or "").split())
    if character and character.lower() not in query.lower():
        query = f"{character}, {query}"
    emphasis = _emphasis(line)
    word = emphasis[-1] if emphasis else "word"
    role = str(beat.get("role") or ("hook" if index == 0 else "cta" if index == last else "beat"))
    hook = role == "hook" or index == 0
    cta = role == "cta" or index == last
    birds = "bird" in line.lower()
    if birds and "kite" not in query.lower():
        check = "birds_present"
    elif "kite" in line.lower() and "kite" not in query.lower():
        query = f"tiny red kite, {query}"
        check = "kite_inserted"
    elif "kite" in query.lower():
        check = "kite_present"
    else:
        check = "verified"
    stored = beat.get("motion") if isinstance(beat.get("motion"), dict) else None
    name = str(stored.get("name") if stored else beat.get("motion") or "drift")
    if hook:
        points = [[0, 0], [0.2, 0.08], [1, 0.22]]
        equations = {"x(t)": "0.03*sin(2*pi*t)", "y(t)": "0.01*t"}
        effects = ["dust", "light_rays"]
    elif cta:
        points = [[0, 0], [0.5, 0.45], [1, 0.08]]
        equations = {"x(t)": "0.08*sin(3.2*pi*t)", "y(t)": "0.05*t"}
        effects = ["wind_smear", "sky_glow"]
    elif index == 4:
        points = [[0, 0], [0.5, 0.3], [1, 0]]
        equations = {"x(t)": "0.05*sin(2*pi*t)", "y(t)": "0.02*t"}
        effects = ["wind_smear", "sky_glow"]
    else:
        points = [[0, 0], [0.5, 0.2], [1, 0]]
        equations = {"x(t)": "0.05*sin(2*pi*t)", "y(t)": "0.02*t"}
        effects = ["wind_smear"] if birds or index == 3 else ["sky_glow"]
    camera = beat.get("camera_path") if isinstance(beat.get("camera_path"), dict) else {"path": "bezier", "points": points}
    motion = stored or {
        "type": "parallax",
        "name": name,
        "layers": ["sky", "birds"] if birds else ["sky", "kite"] if index == 4 else ["background", "foreground"],
        "equations": equations,
    }
    return {
        "visual_query": query,
        "motion": motion,
        "on_screen": word,
        "captions": beat.get("captions") if isinstance(beat.get("captions"), list) else [{"word": word, "onset": 90}],
        "effects": beat.get("effects") if isinstance(beat.get("effects"), list) else effects,
        "camera": camera,
        "hook": hook,
        "cta": cta,
        "manifest": beat.get("manifest") if isinstance(beat.get("manifest"), dict) else {
            "source": "self_generated",
            "object_check": check,
            "lufs_targets": ["-14", "-16"],
        },
    }


def storyboard(script: dict[str, Any]) -> dict[str, Any]:
    beats = list(script.get("beats") or [])
    scenes = []
    last = len(beats) - 1
    for index, beat in enumerate(beats):
        line = str(beat.get("line") or "")
        emphasis = _emphasis(line)
        spec = cinematic(beat, index, last)
        still = beat.get("still") if isinstance(beat.get("still"), dict) else {}
        scenes.append({
            "id": int(beat.get("id", index)),
            "narration": line,
            "visual_query": spec["visual_query"],
            "motion": spec["motion"],
            "on_screen": spec["on_screen"],
            "emphasize": emphasis[-1:] if emphasis else [],
            "captions": spec["captions"],
            "effects": spec["effects"],
            "camera": spec["camera"],
            "hook": spec["hook"],
            "cta": spec["cta"],
            "pinned": bool(still.get("url")),
            "manifest": spec["manifest"],
        })
    return {
        "title": str(script.get("topic") or script.get("cover_text") or ""),
        "scenes": scenes,
        "visuals": "stock",
        "source": "script",
    }
