from __future__ import annotations

import json
from pathlib import Path

from studio.config import Config
from studio.pipeline import FatalStageError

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
        meta = _license_file(path)
        if meta is None:
            raise FatalStageError(f"assemble refused: {path.name} has no sibling .license.json")
        data = json.loads(meta.read_text(encoding="utf-8"))
        if not data.get("source") or not data.get("license") or data.get("commercial_use") is not True:
            raise FatalStageError(f"assemble refused: {path.name} license needs source, license, commercial_use=true")
        ok.append(path)
    return ok


def _license_file(path: Path) -> Path | None:
    for candidate in (path.with_suffix(".license.json"), path.with_name(path.name + ".license.json")):
        if candidate.is_file():
            return candidate
    return None
