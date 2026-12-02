from __future__ import annotations

from pathlib import Path
from typing import Any

_FLUX_TAIL = (
    "volumetric lighting, anamorphic lens, shallow depth of field, "
    "dreamcore atmosphere, masterpiece, ultra realistic, 4k"
)
_CAMERAS = ("slow push-in", "parallax drift", "handheld float", "crane down", "orbit left", "static hero")
_EMOTIONS = ("longing", "wonder", "release", "ache", "hope", "awe", "tender", "catharsis")
_TYPO = ("glow sans", "kinetic serif", "neon outline", "soft blur pop", "beat shake")
_TRANSITIONS = ("flash cut", "zoom wipe", "match dissolve", "whip pan", "light leak")
_GRADES = ("teal orange HDR", "moonlit blue", "warm film grain", "desaturated dream", "sunrise gold")
_OVERLAYS = (["dust", "lens flare"], ["rain", "fog"], ["particles", "bokeh"], ["light rays"], ["embers"])
_DEFAULT_HEROES = (
    "rooftop dreamer under moonlit sky",
    "hands cradling a glowing moon",
    "running shadow across wet pavement",
    "lonely figure in a blurred city crowd",
    "bird in flight against violet clouds",
    "river of light through a dark canyon",
    "two lanterns meeting across a bridge",
    "sunrise finale over the horizon",
)

_ROOT = Path(__file__).resolve().parents[2]
_PROMPT_PATH = _ROOT / "templates" / "lyric-storyboard-prompt.md"


def parse_lyric_lines(text: str) -> list[str]:
    out: list[str] = []
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        out.append(s)
    return out


def prompt_for_lyrics(lyrics: str) -> str:
    body = _PROMPT_PATH.read_text(encoding="utf-8") if _PROMPT_PATH.exists() else ""
    return body.replace("[PASTE LYRICS]", lyrics.strip())


def _hero_subjects(series: dict[str, Any]) -> list[str]:
    raw = series.get("hero_scenes") or _DEFAULT_HEROES
    out: list[str] = []
    for item in raw:
        if isinstance(item, str):
            out.append(item)
        elif isinstance(item, dict):
            out.append(str(item.get("subject") or item.get("title") or ""))
    return [s for s in out if s]


def _flux_prompt(subject: str, look: dict[str, Any]) -> str:
    style = str(look.get("style_prompt") or "").strip()
    return f"cinematic {subject}, {style}, {_FLUX_TAIL}"


def _ltx_prompt(subject: str) -> str:
    return f"5s clip, slow cinematic camera, subtle parallax, {subject}, gentle film grain, no morphing artifacts"


def build_beats(series: dict[str, Any], lines: list[str]) -> list[dict[str, Any]]:
    st = series["structure"]
    look = series["bible"]["look"]
    heroes = _hero_subjects(series)
    if not heroes:
        heroes = list(_DEFAULT_HEROES)
    dur = min(float(st["scene_max_s"]), max(float(st["scene_min_s"]), 2.5))
    beats: list[dict[str, Any]] = []
    last = len(heroes) - 1
    for i, subject in enumerate(heroes):
        line = lines[i % len(lines)] if lines else subject.split(",")[0]
        role = "hook" if i == 0 else "cta" if i == last else "beat"
        beats.append({
            "id": i,
            "role": role,
            "line": line,
            "visual_prompt": _flux_prompt(subject, look),
            "negative_prompt": look.get("negative_prompt", ""),
            "camera": _CAMERAS[i % len(_CAMERAS)],
            "duration": dur,
            "emotion": _EMOTIONS[i % len(_EMOTIONS)],
            "flux_prompt": _flux_prompt(subject, look),
            "ltx_prompt": _ltx_prompt(subject),
            "typography": _TYPO[i % len(_TYPO)],
            "transition": _TRANSITIONS[i % len(_TRANSITIONS)],
            "color_grade": _GRADES[i % len(_GRADES)],
            "overlay_effects": list(_OVERLAYS[i % len(_OVERLAYS)]),
            "motion": "drift" if role != "cta" else "soar",
            "edit_notes": "CapCut: slow zoom, parallax, beat markers, large lyric layer",
        })
    return beats


def export_board(beats: list[dict[str, Any]], *, title: str, workflow: str) -> dict[str, Any]:
    return {
        "title": title,
        "workflow": workflow,
        "visuals": "motion_comic",
        "image_tool": "flux_dev_or_schnell",
        "animate_tool": "kenburns_or_ltx_local",
        "finish_tool": "capcut_desktop",
        "stock_overlays": ["mixkit", "pixabay", "videvo", "pexels"],
        "scenes": [
            {
                "scene": b["id"] + 1,
                "duration_s": b["duration"],
                "line": b["line"],
                "flux_image_prompt": b["flux_prompt"],
                "camera_movement": b["camera"],
                "ltx_video_prompt": b["ltx_prompt"],
                "typography": b["typography"],
                "transition": b["transition"],
                "color_grade": b["color_grade"],
                "overlays": b.get("overlay_effects", []),
            }
            for b in beats
        ],
    }


def lyrics_payload(theme: str, lines: list[str]) -> dict[str, Any]:
    return {
        "theme": theme,
        "tempo_bpm": 0,
        "rhyme_scheme": "imported",
        "original": bool(lines),
        "sections": [{"type": "lyrics", "lines": [{"text": ln, "syllables": 0} for ln in lines]}],
    }
