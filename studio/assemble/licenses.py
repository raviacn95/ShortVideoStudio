from __future__ import annotations

import json
import logging
from pathlib import Path

from studio.config import Config

log = logging.getLogger("studio.assemble")
MEDIA = {".wav", ".mp3", ".flac", ".m4a", ".ogg", ".aac"}


def media_dir(cfg: Config, kind: str) -> Path:
    home = cfg.home / "assets" / kind
    if home.is_dir():
        return home
    return cfg.root / "assets" / kind


def licensed(cfg: Config, kind: str) -> list[Path]:
    folder = media_dir(cfg, kind)
    if not folder.is_dir():
        return []
    ok: list[Path] = []
    for path in sorted(folder.iterdir()):
        if not path.is_file() or path.suffix.lower() not in MEDIA:
            continue
        problem = license_problem(path)
        if problem:
            # Never used, but one stray file must not block every render. QA re-checks what was used.
            log.warning("media_skipped", extra={"kind": kind, "file": path.name, "reason": problem})
            continue
        ok.append(path)
    return ok


def license_problem(path: Path) -> str | None:
    """Why this media file may not be used, or None when its license is usable."""
    meta = _license_file(path)
    if meta is None:
        return "no sibling .license.json"
    try:
        data = json.loads(meta.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return f"unreadable license: {exc}"
    if not data.get("source") or not data.get("license") or data.get("commercial_use") is not True:
        return "license needs source, license, commercial_use=true"
    return None


def _license_file(path: Path) -> Path | None:
    for candidate in (path.with_suffix(".license.json"), path.with_name(path.name + ".license.json")):
        if candidate.is_file():
            return candidate
    return None
