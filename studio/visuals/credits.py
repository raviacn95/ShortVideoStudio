from __future__ import annotations

import json
from pathlib import Path
from typing import Any

FREE = {"cc0", "pdm", "pexels", "original", "provider-terms"}
NONCOMMERCIAL = {"by-nc", "by-nc-sa", "by-nc-nd", "noncommercial", "polyform-noncommercial"}


def row(sid: int, query: str, source: str, license_name: str, creator: str = "", page: str = "", title: str = "") -> dict[str, Any]:
    lic = license_name.lower().strip() or "unknown"
    blocked = lic in NONCOMMERCIAL or "noncommercial" in lic
    return {
        "id": sid,
        "query": query,
        "source": source,
        "license": lic,
        "creator": creator,
        "page": page,
        "title": title,
        "commercial_use": lic in FREE and not blocked,
        "noncommercial": blocked,
        "cc0": lic == "cc0",
        "public_domain": lic == "pdm",
    }


def write(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rows, indent=2), encoding="utf-8")


def blocked(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [item for item in rows if item.get("noncommercial") or item.get("commercial_use") is not True]


def load(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, list) else []
