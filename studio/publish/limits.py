from __future__ import annotations

from datetime import timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml

from studio.config import Config
from studio.pipeline import FatalStageError


def zone(name: str) -> timezone | ZoneInfo:
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError:
        if name == "Asia/Kolkata":
            return timezone(timedelta(hours=5, minutes=30))
        return timezone.utc


def load_publish(cfg: Config) -> dict[str, Any]:
    path = cfg.configs_dir / "publish.yaml"
    if not path.is_file():
        raise FatalStageError(f"publish: missing {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise FatalStageError("publish.yaml must be a mapping")
    return data
