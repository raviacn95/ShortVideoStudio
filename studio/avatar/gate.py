from __future__ import annotations

from pathlib import Path

from studio.config import Config
from studio.voice.consent import ConsentError, require_likeness

MEDIA = {".png", ".jpg", ".jpeg", ".webp", ".mp4", ".mov", ".webm"}


def avatars_root(cfg: Config) -> Path:
    home = cfg.home / "assets" / "avatars"
    if home.is_dir():
        return home
    return cfg.root / "assets" / "avatars"


def require_face(cfg: Config, name: str) -> tuple[Path, dict]:
    consent = require_likeness(cfg, name)
    root = avatars_root(cfg).resolve()
    folder = (root / name).resolve()
    try:
        folder.relative_to(root)
    except ValueError as exc:
        raise ConsentError("avatar refused: face must live under assets/avatars/<name>/") from exc
    if not folder.is_dir():
        raise ConsentError(f"avatar refused: missing avatar dir {folder.as_posix()}")
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() in MEDIA and p.is_file())
    if not files:
        raise ConsentError(f"avatar refused: no face image or clip in {folder.as_posix()}")
    return files[0], consent
