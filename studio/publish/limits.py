from __future__ import annotations

import os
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


def publish_adapter(data: dict[str, Any]) -> str:
    if os.environ.get("STUDIO_PUBLISH_ADAPTER") == "mock":
        return "publish_mock"
    provider = str(data.get("provider") or "graph_api")
    if provider not in {"graph_api", "postiz"}:
        raise FatalStageError(f"publish.yaml: unknown provider {provider!r}")
    return provider


def load_publish(cfg: Config) -> dict[str, Any]:
    path = cfg.configs_dir / "publish.yaml"
    if not path.is_file():
        raise FatalStageError(f"publish: missing {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise FatalStageError("publish.yaml must be a mapping")
    return data
