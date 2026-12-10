"""Paper-collage explainer craft from vox-director (MIT), without its paid cloud path.

Pin: vendor/vox-director @ 6a85a7c341610442a6a5b1885e6e0217ab82a11f
Repo: https://github.com/Alisa0808/vox-director  (c) 2026 Alisa Qian

The skill's main route runs on the Atlas Cloud API (nano-banana-2 keyframes, gemini-omni-flash
and Kling motion, xai TTS, minimax music) and needs ATLASCLOUD_API_KEY. That spends money, so
it stays OFF: `cloud_allowed()` is true only when the key is set AND the job passes
`vox_atlas_ok: true`. Without both, this module offers only the free parts:
  * the narrative arc library (references/beat-layer.md: hook_payoff, pas, timeline, ...),
  * the look and prompt guide (references/prompt-guide.md) for our own Flux/Pollinations stills,
  * the local ffmpeg/Pillow recipes it documents.
Its scripts/assemble.py burns a hard-coded "Made with Atlas Cloud" watermark, so our own
assemble stage is used instead. Face-swap or real-person likeness work is not used.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "vendor" / "vox-director"
PIN = "6a85a7c341610442a6a5b1885e6e0217ab82a11f"
CREDIT = "Collage craft: vox-director by Alisa Qian, MIT"
REFERENCES = ("beat-layer", "prompt-guide", "local-engine", "models-and-gotchas", "voices", "host-mode")
_ARC_ROW = re.compile(r"^\|\s*`([a-z_]+)`\s*\|\s*([^|]+)\|\s*([^|]+)\|")


def reference(name: str) -> Path:
    if name not in REFERENCES:
        raise KeyError(f"vox-director reference {name!r} not in {REFERENCES}")
    path = SKILL / "references" / f"{name}.md"
    if not path.is_file():
        raise FileNotFoundError(f"vendor/vox-director not cloned at {PIN}")
    return path


def arcs() -> dict[str, dict[str, str]]:
    """The narrative arc library: token -> {when, shape}."""
    out: dict[str, dict[str, str]] = {}
    for line in reference("beat-layer").read_text(encoding="utf-8").splitlines():
        match = _ARC_ROW.match(line)
        if match:
            out[match.group(1)] = {"when": match.group(2).strip(), "shape": match.group(3).strip()}
    return out


def cloud_allowed(params: dict[str, Any] | None = None) -> bool:
    """Atlas Cloud calls cost money: both the key and an explicit per-job yes are required."""
    return bool(os.environ.get("ATLASCLOUD_API_KEY")) and bool((params or {}).get("vox_atlas_ok") is True)


def write_brief(out_dir: Path, topic: str, arc: str = "hook_payoff") -> Path:
    library = arcs()
    if arc not in library:
        raise KeyError(f"vox arc {arc!r} not in {sorted(library)}")
    out_dir.mkdir(parents=True, exist_ok=True)
    text = "\n".join([
        f"# Collage brief: {topic}", "",
        f"- Arc: {arc} ({library[arc]['shape']})",
        f"- Look guide: {reference('prompt-guide')}",
        f"- Beat and shot rules: {reference('beat-layer')}",
        "- Stills: our free Flux/Pollinations path (adapters/ai_stills.py). No Atlas Cloud.",
        "- Assemble: our assemble stage (no third-party watermark).",
        f"- Credit line: {CREDIT}", ""])
    path = out_dir / "vox-brief.md"
    path.write_text(text, encoding="utf-8")
    return path


class VoxDirector:
    """Pipeline provider. Dry-run records the pin; a real run writes a brief and never calls Atlas Cloud."""

    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Any, stage: Any, ctx: Any) -> dict[str, str]:
        if ctx.dry_run or not job.params.get("vox_arc"):
            return {"vox_director": PIN}
        write_brief(job.dir, job.topic, str(job.params["vox_arc"]))
        return {"vox_director": "vox-brief.md"}
