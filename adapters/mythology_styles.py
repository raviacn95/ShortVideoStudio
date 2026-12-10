"""Seven Indian-mythology reel styles, read straight from their SKILL.md files.

Source of truth: .agents/skills/mythology-*/SKILL.md (installed verbatim from the user's style pack).
This module never restates a skill's text. It parses the "Visual direction" block of each file
(palette, BPM range, animation grammar, rejection checks, ...) and adds only the pipeline mapping the
files cannot hold: which series id carries the style, the caption overrides the assemble stage
reads, and the still-image prompt template. A test compares the two so they cannot drift apart.

The screenshots the skills name (IMG_10xx.PNG) are provenance only and are not bundled; the skills
say so themselves. Nothing here fetches or copies third-party art, music or captions.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / ".agents" / "skills"
BRIEF = "myth-style-brief.md"

SECTIONS = ("Reference match", "Look", "Palette and rendering", "Characters", "Animation grammar", "Framing",
            "Caption treatment", "Music and SFX", "Preferred implementation", "Shot example", "Style rejection checks")
SHOT_TABLE = ("shot ID", "in/out time", "exact VO phrase", "characters", "setting", "framing", "action and reaction",
              "camera move", "caption cue", "music/SFX cues", "required assets", "transition")

# 16-bit look: sprites live on a 360x640 stage and are upscaled exactly 3x with nearest-neighbour.
PIXEL_NATIVE = (360, 640)
PIXEL_SCALE = 3
PIXEL_SPRITE_FPS = (6, 10, 15)   # each divides the 30 fps export evenly

_COMMON_CAPTIONS = {"size": 62, "stroke_width": 6, "shadow": 2, "fade_ms": 120, "uppercase": False, "pop": 104,
                    "max_lines": 2, "words_min": 3, "words_max": 5}
_BOX_X = {"x0": 90, "x1": 900}   # the skills' working safe rectangle is x=90-900


def _caption(color: str, highlight: str, stroke: str, y: tuple[int, int], **extra: Any) -> dict[str, Any]:
    """Caption overrides plus the box they sit in; y is the band (y0, y1) on a 1080x1920 frame."""
    centre = (y[0] + y[1]) / 2 / 1920
    captions = {**_COMMON_CAPTIONS, "color": color, "highlight": highlight, "stroke": stroke,
                "position": round(centre, 3), **extra}
    return {"captions": captions, "caption_box": {**_BOX_X, "y0": y[0], "y1": y[1]}}


# id -> pipeline mapping. `flux` is the per-series still prompt; {prompt} is the writer's scene prompt.
_NO_TEXT = "No text, no watermark, no logo, no platform interface."
STYLES: dict[str, dict[str, Any]] = {
    "folk_scroll": {
        "skill": "mythology-folk-scroll", "title": "Folk Scroll Myths",
        **_caption("#F3E3B9", "#D8A52B", "#25112F", (300, 580)),
        "flux": "Vertical 9:16 flat Indian folk-scroll illustration, {prompt}. Slender profile figures with almond eyes and strong "
                "outlines, patterned clothing, geometric border, midnight plum #25112F and indigo #17304D sky with sparse stars, "
                "vermilion, mustard and parchment accents, figures in the lower 60 percent with open sky above. " + _NO_TEXT},
    "cutout_puppets": {
        "skill": "mythology-cutout-puppets", "title": "Cutout Puppet Myths",
        **_caption("#FFFFFF", "#FFD400", "#29110B", (1320, 1500)),
        "flux": "Vertical 9:16 articulated paper-puppet animation frame, {prompt}. Rounded faces, thick 6px dark brown outlines, "
                "visibly segmented limbs with joint discs, warm palace interior in burnt orange and ochre with burgundy and emerald "
                "accents, layered wall, arch, floor and lamp planes, mostly flat fills. " + _NO_TEXT},
    "luminous_diorama": {
        "skill": "mythology-luminous-diorama", "title": "Luminous Temple Myths",
        **_caption("#FFF0C7", "#D4A23B", "#101B38", (1240, 1500)),
        "flux": "Vertical 9:16 luminous 2.5D temple diorama, {prompt}. Flat illustrated figures on separate depth planes, ornate vertical "
                "arch, deep indigo night sky #101B38, dark maroon, brass lamps and a glowing doorway in aged gold, bounded bloom, "
                "sparse dust motes, crisp linework, brightest light only on the focal point. " + _NO_TEXT},
    "painterly_storybook": {
        "skill": "mythology-painterly-storybook", "title": "Painterly Storybook Myths",
        **_caption("#EEE2C9", "#D79A37", "#2B1A10", (1150, 1420)),
        "flux": "Vertical 9:16 semi-realistic painterly storybook illustration, {prompt}. Fine outlines, softly modelled faces, "
                "delicate hair, warm atmospheric light, restrained painted background in cream, saffron, taupe, muted slate and "
                "walnut, light paper texture, serious epic tone, exact hands, no glossy skin. " + _NO_TEXT},
    "cinematic_cel": {
        "skill": "mythology-cinematic-cel", "title": "Cel-Shaded Epic Myths",
        **_caption("#FFFFFF", "#D8AD48", "#1A1226", (1240, 1500), words_max=6),
        "flux": "Vertical 9:16 cinematic cel-shaded 2D epic, {prompt}. Bold heroic silhouette, angular Indian costume, clean outlines, "
                "two or three tone cel shading with one shadow direction, dramatic sunset in peach #F5AE73, crimson, violet and "
                "blue-grey, gold accents, low angle, foreground clouds for depth. " + _NO_TEXT},
    "chibi_cartoon": {
        "skill": "mythology-chibi-cartoon", "title": "Chibi Myths",
        **_caption("#FFFFFF", "#FFD400", "#30221D", (1260, 1500), words_min=2, words_max=4),
        "flux": "Vertical 9:16 minimal chibi cartoon, {prompt}. Adult characters drawn about 2.5 to 3 heads tall with large heads, "
                "bold flat shapes, dark brown #30221D outlines, side-view palace or village with a clear ground plane, warm sand, "
                "royal red, leaf green and dusky purple, uncluttered background, no plastic 3D. " + _NO_TEXT},
    "pixel_art": {
        "skill": "mythology-pixel-art", "title": "Pixel Art Myths",
        **_caption("#FFFFFF", "#E2A33A", "#182544", (1320, 1500)),
        "flux": "Vertical 9:16 original 16-bit style pixel art, {prompt}. Clustered pixels with deliberate limited dithering, one 24 to "
                "32 colour palette of indigo #182544, dusk violet, terracotta, saffron, pale gold and muted green, readable "
                "full-body sprites, tiled Indian temple or village scene, single consistent pixel size. " + _NO_TEXT},
}
SERIES = {sid: f"myth_{sid}" for sid in STYLES}
_BY_SERIES = {series: sid for sid, series in SERIES.items()}

_HEX = re.compile(r"#[0-9A-Fa-f]{6}\b")
_BPM = re.compile(r"(\d+)\s*[–-]\s*(\d+)\s*BPM")
_HEAD = re.compile(r"^\*\*([^:*]+):\*\*\s*(.*)$")


def skill_path(style: str) -> Path:
    return SKILLS / _entry(style)["skill"] / "SKILL.md"


def _entry(style: str) -> dict[str, Any]:
    if style not in STYLES:
        raise KeyError(f"mythology style {style!r} not in {sorted(STYLES)}")
    return STYLES[style]


def sections(style: str) -> dict[str, str]:
    """The Visual direction block of a skill: bold heading -> paragraph. The shared task text below it is not parsed."""
    path = skill_path(style)
    if not path.is_file():
        raise FileNotFoundError(f"{path} is missing; reinstall the mythology style pack")
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## Task and defaults"):
            break
        match = _HEAD.match(line)
        if match:
            out[match.group(1).strip()] = match.group(2).strip()
    return out


def description(style: str) -> str:
    for line in skill_path(style).read_text(encoding="utf-8").splitlines():
        if line.startswith("description:"):
            return line.partition(":")[2].strip().strip('"')
    raise ValueError(f"{skill_path(style)} has no description")


def palette(style: str) -> list[str]:
    seen: list[str] = []
    for hex_value in _HEX.findall(sections(style)["Palette and rendering"]):
        if hex_value.upper() not in seen:
            seen.append(hex_value.upper())
    return seen


def bpm_range(style: str) -> tuple[int, int]:
    match = _BPM.search(sections(style)["Music and SFX"])
    if not match:
        raise ValueError(f"{style}: no BPM range in the Music and SFX paragraph")
    return int(match.group(1)), int(match.group(2))


def caption_overrides(style: str) -> dict[str, Any]:
    return {"captions": dict(_entry(style)["captions"]), "caption_box": dict(_entry(style)["caption_box"])}


def ai_prompt(style: str, scene_prompt: str) -> str:
    return str(_entry(style)["flux"]).replace("{prompt}", scene_prompt)


def style_for_series(series: str | None) -> str | None:
    return _BY_SERIES.get(str(series or ""))


def pixel_filter() -> str:
    """ffmpeg filter for the pixel look: exact 3x nearest-neighbour; captions are burned after it at full resolution."""
    return f"scale=iw*{PIXEL_SCALE}:ih*{PIXEL_SCALE}:flags=neighbor"


def pixel_fps_ok(sprite_fps: int, export_fps: int = 30) -> bool:
    return sprite_fps in PIXEL_SPRITE_FPS and export_fps % sprite_fps == 0


def fingerprint() -> str:
    """Short hash of all seven skill files: the dry-run pin, so an edited or missing skill is visible."""
    digest = hashlib.sha256()
    for style in sorted(STYLES):
        digest.update(style.encode())
        digest.update(skill_path(style).read_bytes())
    return digest.hexdigest()[:16]


def write_brief(out_dir: Path, topic: str, style: str) -> Path:
    parts = sections(style)
    entry = _entry(style)
    lo, hi = bpm_range(style)
    lines = [f"# {entry['title']} brief: {topic}", "",
             f"- Skill (full task, capability and delivery rules): {skill_path(style)}",
             f"- Series id: {SERIES[style]}   Palette: {' '.join(palette(style))}   Score: {lo}-{hi} BPM",
             "- The supplied voiceover is the editorial master: no shortening, rewriting, translating or replacing it.",
             "- Captions and titles are rendered by our assemble stage, never inside generated art.",
             "- Screenshots named in the skill are provenance only: copy no platform UI, names, logos or counters.", ""]
    lines += [f"## {name}\n{parts[name]}\n" for name in SECTIONS if name in parts]
    lines += ["## Caption overrides (configs/series.yaml)", f"- {entry['captions']}", f"- box: {entry['caption_box']}", "",
              "## Shot table columns", "| " + " | ".join(SHOT_TABLE) + " |", "|" + " --- |" * len(SHOT_TABLE), ""]
    if style == "pixel_art":
        lines += [f"## Pixel grid\n- Native {PIXEL_NATIVE[0]}x{PIXEL_NATIVE[1]}, upscale with `{pixel_filter()}`; "
                  f"sprite fps {PIXEL_SPRITE_FPS}.", ""]
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / BRIEF
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


class MythologyStyles:
    """Pipeline provider. Dry-run records the skill-pack fingerprint; a real run writes the style brief.

    The style comes from job param `myth_style` or, failing that, from a `myth_*` series.
    """

    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Any, stage: Any, ctx: Any) -> dict[str, str]:
        if ctx.dry_run:
            return {"mythology_styles": fingerprint()}
        style = str(job.params.get("myth_style") or style_for_series(getattr(job, "series", None)) or "")
        if not style:
            return {"mythology_styles": fingerprint()}
        write_brief(job.dir, job.topic, style)
        return {"mythology_styles": BRIEF}
