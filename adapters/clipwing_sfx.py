"""Use Clipwing Real SFX's bundled CC0 UI cues in the assemble soundscape."""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PIN = "edbefcbc3474869e6cc1e8a7ca583b0efd0dab7e"
SKILL = ROOT / ".claude" / "skills" / "real-sfx"
UISFX = SKILL / "vendor" / "node_modules" / "uisfx"
MANIFEST = UISFX / "manifest.json"
_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
MAX_EVENTS = 48


def missing() -> list[str]:
    return [f"Clipwing CC0 UI sound pack missing: {MANIFEST}"] if not MANIFEST.is_file() else []


def prepare_ui_cues(events: Any, output_dir: Path, *, duration_s: float) -> tuple[Path, list[tuple[str, float, float]], list[dict[str, Any]]]:
    """Copy explicitly requested CC0 UI cues into the soundscape sample format."""
    problems = missing()
    if problems:
        raise RuntimeError("Clipwing SFX is unavailable: " + "; ".join(problems))
    if not isinstance(events, list) or not events or len(events) > MAX_EVENTS:
        raise ValueError(f"clipwing_ui_cues must be a list of 1 to {MAX_EVENTS} events")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    pack_names = {str(pack["name"]) for pack in manifest.get("packs", [])}
    assets = manifest.get("assets", [])
    out = Path(output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    cues: list[tuple[str, float, float]] = []
    records: list[dict[str, Any]] = []
    root = UISFX.resolve()

    for index, event in enumerate(events):
        if not isinstance(event, dict):
            raise ValueError(f"clipwing_ui_cues[{index}] must be an object")
        cue = str(event.get("cue") or "").strip().lower()
        pack = str(event.get("pack") or "studio").strip().lower()
        if not _NAME.fullmatch(cue) or pack not in pack_names:
            raise ValueError(f"clipwing_ui_cues[{index}] has an unknown cue or pack")
        try:
            at = float(event.get("at_s", event.get("time_s", event.get("t"))))
        except (TypeError, ValueError):
            raise ValueError(f"clipwing_ui_cues[{index}] needs at_s (seconds)") from None
        if not 0 <= at < float(duration_s):
            raise ValueError(f"clipwing_ui_cues[{index}].at_s is outside the video")
        asset = next((a for a in assets if a.get("cue") == cue and a.get("pack") == pack), None)
        if not asset:
            raise ValueError(f"Clipwing has no {cue!r} cue in the {pack!r} pack")
        source = (UISFX / str(asset.get("files", {}).get("mp3", {}).get("path", ""))).resolve()
        if not source.is_relative_to(root) or not source.is_file():
            raise RuntimeError(f"Clipwing asset path is missing or invalid: {cue}/{pack}")
        key = f"clipwing_ui_{index:03d}"
        shutil.copyfile(source, out / f"{key}.mp3")
        license_data = {
            "source": "Clipwing Real SFX uisfx bundle",
            "source_repo": "https://github.com/Clipwing/skills",
            "source_commit": PIN,
            "license": "CC0-1.0",
            "cue": cue,
            "pack": pack,
            "commercial_use": True,
            "credit_required": False,
        }
        (out / f"{key}.license.json").write_text(json.dumps(license_data, indent=2), encoding="utf-8")
        length = min(float(asset.get("duration") or 0.4), max(0.4, float(duration_s) - at))
        cues.append((key, at, length))
        records.append({"cue": cue, "pack": pack, "at_s": round(at, 3), "asset": key, "license": "CC0-1.0"})

    return out, cues, records
