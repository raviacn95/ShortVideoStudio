"""Launch/promo videos via /brag (MIT), rendered through our local HyperFrames adapter.

Pin: vendor/brag @ 06379432a9243c951dfcc051153be18d2d261044
Repo: https://github.com/latent-spaces/brag

/brag is an agent skill: the story, storyboard and HyperFrames composition are written by the
host agent (see vendor/brag/skills/brag/SKILL.md). What this module owns is the deterministic
edge around it:
  * a brief that hands the agent our brand, format and licensing limits,
  * the bundled music with its CC BY 4.0 credit (Sascha Ende, ende.app), staged with the
    .license.json that studio/assemble/licenses.py requires, plus its beat cues,
  * the render, through adapters.hyperframes (local only, no HeyGen account or telemetry).

Bundled SFX are Kenney (CC0). The music is NOT covered by the repo's MIT license: any video that
uses a track must carry MUSIC_CREDIT in its description.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from adapters.hyperframes import render_html

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "vendor" / "brag" / "skills" / "brag"
PIN = "06379432a9243c951dfcc051153be18d2d261044"
MUSIC_CREDIT = "Music: Sascha Ende, ende.app (CC BY 4.0)"
SFX_CREDIT = "Sound effects: Kenney, kenney.nl (CC0)"
_MUSIC_DIR = SKILL / "assets" / "music"
_FORMATS = {"vertical": "1080x1920", "square": "1080x1080", "landscape": "1920x1080"}


def music_tracks() -> list[Path]:
    return sorted(_MUSIC_DIR.glob("*.mp3"))


def music_cues(track: Path) -> dict[str, Any]:
    """Beat and strong-cue times for a bundled track ({} if the preset is missing)."""
    path = _MUSIC_DIR / "cues" / f"{track.stem}.music-cues.json"
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {"tempo": data.get("tempo"), "duration": data.get("duration"),
            "beats": data.get("beats") or [], "strong_cues": data.get("strongCues") or []}


def stage_music(track: Path, dest_dir: Path) -> Path:
    """Copy a bundled track next to a .license.json so licensed() accepts it."""
    if track.parent != _MUSIC_DIR or not track.is_file():
        raise FileNotFoundError(f"not a bundled brag track: {track}")
    dest_dir.mkdir(parents=True, exist_ok=True)
    out = dest_dir / track.name
    shutil.copy2(track, out)
    meta = {"source": "https://ende.app/en (via latent-spaces/brag)", "license": "CC BY 4.0",
            "commercial_use": True, "credit": MUSIC_CREDIT, "attribution_required": True}
    out.with_suffix(".license.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return out


def write_brief(out_dir: Path, topic: str, *, tone: str = "default", fmt: str = "vertical",
                duration_s: int = 20, voice: bool = False) -> Path:
    """Write brag-brief.md for the host agent. Voiceover stays off unless asked, like /brag."""
    if fmt not in _FORMATS:
        raise ValueError(f"brag format {fmt!r} not in {sorted(_FORMATS)}")
    out_dir.mkdir(parents=True, exist_ok=True)
    text = "\n".join([
        f"# Brag brief: {topic}", "",
        f"- Tone: {tone}", f"- Frame: {fmt} ({_FORMATS[fmt]}), 30 fps, about {duration_s} s",
        f"- Voiceover: {'on (Kokoro)' if voice else 'off'}",
        "- Follow vendor/brag/skills/brag/SKILL.md and its references/.",
        "- Render locally with adapters.hyperframes (no cloud render, no HeyGen account).",
        "- Vertical safe zone: keep readable text between 13% and 80% of the height.",
        f"- Required credit if a bundled track is used: {MUSIC_CREDIT}",
        f"- SFX credit if Kenney sounds are used: {SFX_CREDIT}",
        "- No real people's names, faces or data in the video; use fictional stand-ins.", ""])
    path = out_dir / "brag-brief.md"
    path.write_text(text, encoding="utf-8")
    return path


def render_composition(project: Path, output: Path, *, quality: str = "draft") -> Path:
    return render_html(project, output, quality=quality)


class Brag:
    """Pipeline provider. Dry-run records the pin; a real run renders job.params['brag_dir']."""

    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Any, stage: Any, ctx: Any) -> dict[str, str]:
        project = job.params.get("brag_dir")
        if ctx.dry_run or not project:
            return {"brag": PIN}
        dest = job.dir / "clips" / "brag.mp4"
        render_composition(Path(str(project)), dest, quality=ctx.quality)
        return {"brag": "clips/brag.mp4", "credit": MUSIC_CREDIT}
