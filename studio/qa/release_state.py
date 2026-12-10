"""A finished MP4 is a release candidate until a named person listens.

The state names come from the MIT explainer skill (wzwailr/creating-explainer-videos-skill).
Automation may write the candidate. Only mark_listened() may set passed.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

PENDING = "release_candidate_pending_human_listen"
PASSED = "passed"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def release_path(video: Path) -> Path:
    return video.with_name(video.stem + "_release.json")


def write_release_candidate(video: Path, title: str) -> Path:
    if not video.is_file():
        raise FileNotFoundError(video)
    payload = {
        "state": PENDING,
        "video": video.name,
        "sha256": _sha256(video),
        "title": title,
        "reviewer": "",
        "listened": False,
        "written_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    path = release_path(video)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def mark_listened(video: Path, reviewer: str) -> Path:
    name = reviewer.strip()
    if not name:
        raise ValueError("passed requires a named reviewer")
    path = release_path(video)
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("sha256") != _sha256(video):
        raise ValueError("release refused: video changed since the candidate was written")
    data["state"] = PASSED
    data["reviewer"] = name
    data["listened"] = True
    data["passed_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return path
