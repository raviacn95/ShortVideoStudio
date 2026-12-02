from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


def path_for(configs: Path) -> Path:
    return configs / "learned.yaml"


def read_learned(configs: Path) -> dict[str, Any]:
    path = path_for(configs)
    if not path.is_file():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return data if isinstance(data, dict) else {}


def applied_patterns(configs: Path) -> list[str]:
    data = read_learned(configs)
    if not data.get("applied"):
        return []
    return [str(item) for item in data.get("hooks") or []]


def write_proposals(configs: Path, proposals: dict[str, Any]) -> Path:
    payload = {"applied": False, **proposals}
    path = path_for(configs)
    path.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")
    return path


def apply(configs: Path) -> Path:
    data = read_learned(configs)
    data["applied"] = True
    path = path_for(configs)
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path
