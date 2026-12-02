from __future__ import annotations

from typing import Any

import yaml

from studio.config import Config
from studio.pipeline import FatalStageError


def load_limits(cfg: Config) -> dict[str, Any]:
    path = cfg.configs_dir / "qa.yaml"
    if not path.is_file():
        raise FatalStageError(f"qa: missing {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise FatalStageError("qa.yaml must be a mapping")
    return data


def load_yaml(cfg: Config, name: str) -> dict[str, Any]:
    path = cfg.configs_dir / name
    if not path.is_file():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return data if isinstance(data, dict) else {}
