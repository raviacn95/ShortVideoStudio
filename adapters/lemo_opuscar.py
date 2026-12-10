"""Film-style library from Lemo-Opuscar (mixed license: read the terms below).

Pin: vendor/lemo-opuscar @ 439b98af08b04400f8fd8a8dd19cd773c0c96532 (sparse checkout: no stills,
posters or docs/ images). Repo: https://github.com/lemomo-ai/lemo-opuscar

It is a style library for a coding agent: each styles/<slug>/STYLE.md says how a style looks and
sounds, DIRECTOR.md and TECHNIQUE.md say how to direct and build the film in code. This module
finds a style and writes a short brief for the agent. It never copies, bundles or republishes
those docs, and it never renders anything.

License map (vendor/lemo-opuscar/LICENSE):
  * code (core/, tools/, plugin/, demo code): MIT
  * every *.md and the image prompts: CC BY-NC 4.0, plus a standing permission to read, follow
    and adapt the docs to make our own films, commercial and client films included, and to keep
    them in the project files delivered for that film. NOT covered: sharing or selling the docs,
    or putting them into a product or service run for commercial advantage (that needs a
    commercial licence from the owner). vendor/ is gitignored, so the docs are never shipped.
  * films you make are yours, no credit needed. Third-party material in them keeps its terms.
  * excluded: Clawd (Anthropic's), third-party product interfaces and trademarks, real people's
    likeness or voices, and six demo narration tracks (Edge TTS / Doubao TTS).
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "vendor" / "lemo-opuscar"
PIN = "439b98af08b04400f8fd8a8dd19cd773c0c96532"
CREDIT = "Style: Lemo-Opuscar by Lemomo (LemoLab), https://github.com/lemomo-ai/lemo-opuscar"
_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]*$")

# Styles whose own subject matter needs material the license excludes. Refused, not warned.
RESTRICTED = {
    "living-screencast": "redraws Clawd (Anthropic) and the Claude app interface; no licence for either",
    "news-package": "shows Google and Meta marks; its demo narration is a Doubao TTS track",
    "game-show": "names GPT, Claude and Gemini in its demo; third-party names are not licensed",
}


class StyleRestricted(RuntimeError):
    pass


def styles() -> list[dict[str, Any]]:
    """Every style's style.json (slug, en, cn, category_en, uses, dur), sorted by slug."""
    out = []
    for path in sorted((LIB / "styles").glob("*/style.json")):
        if path.parent.name.startswith("_"):  # _template is the author's scaffold, not a style
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        data["restricted"] = RESTRICTED.get(str(data.get("slug")))
        out.append(data)
    return out


def find_style(query: str) -> dict[str, Any]:
    """Match an English name, Chinese name or folder slug. KeyError when nothing matches."""
    q = query.strip().lower()
    for item in styles():
        if q in {str(item.get("slug", "")).lower(), str(item.get("en", "")).lower(), str(item.get("cn", "")).lower()}:
            return item
    raise KeyError(f"no Lemo-Opuscar style named {query!r}")


def style_doc(slug: str) -> Path:
    if not _SLUG.match(slug):
        raise ValueError(f"lemo style slug {slug!r} is not a folder name")
    if slug in RESTRICTED:
        raise StyleRestricted(f"{slug}: {RESTRICTED[slug]}")
    doc = LIB / "styles" / slug / "STYLE.md"
    if not doc.is_file():
        raise FileNotFoundError(f"vendor/lemo-opuscar has no styles/{slug}/STYLE.md")
    return doc


def director_docs() -> tuple[Path, Path]:
    return LIB / "DIRECTOR.md", LIB / "TECHNIQUE.md"


def write_brief(out_dir: Path, slug: str, topic: str, *, seconds: int = 45) -> Path:
    """Write lemo-brief.md: where the agent reads the style, plus the limits that apply to our films."""
    doc = style_doc(slug)
    director, technique = director_docs()
    out_dir.mkdir(parents=True, exist_ok=True)
    text = "\n".join([
        f"# Lemo-Opuscar brief: {topic}", "",
        f"- Style: {slug} (read {doc})",
        f"- How to direct: {director}", f"- How to build: {technique}",
        f"- Length: about {int(seconds)} s. Output: 1080x1920 for Shorts unless the job says otherwise.",
        "- Everything is drawn in code, frame by frame. No video model, no stock footage.",
        "- Narration: our Rv Audio / Kokoro voice only. Never the demo narration tracks.",
        "- Do not draw Clawd, the Claude app interface, or any third-party logo or interface.",
        "- Do not copy the style docs into this repo or into anything we publish or sell.",
        f"- Credit line (optional, not required for our films): {CREDIT}", ""])
    path = out_dir / "lemo-brief.md"
    path.write_text(text, encoding="utf-8")
    return path


class LemoOpuscar:
    """Pipeline provider. Dry-run records the pin; a real run writes a brief for job.params['lemo_style']."""

    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Any, stage: Any, ctx: Any) -> dict[str, str]:
        slug = job.params.get("lemo_style")
        if ctx.dry_run or not slug:
            return {"lemo_opuscar": PIN}
        write_brief(job.dir, str(slug), job.topic)
        return {"lemo_opuscar": "lemo-brief.md"}
