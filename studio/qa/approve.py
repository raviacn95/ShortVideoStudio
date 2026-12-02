from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from studio.jobs import Job
from studio.pipeline import FatalStageError
from studio.visuals.credits import blocked, load


def video_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def assert_publishable(job: Job) -> None:
    approval = job.dir / "approval.json"
    final = job.dir / "final.mp4"
    if not approval.is_file():
        raise FatalStageError("publish refused: missing approval.json")
    if not final.is_file():
        raise FatalStageError("publish refused: missing final.mp4")
    data = json.loads(approval.read_text(encoding="utf-8"))
    current = video_hash(final)
    if data.get("video_hash") != current:
        raise FatalStageError("publish refused: approval hash does not match final.mp4")
    if blocked(load(job.dir / "clips" / "credits.json")):
        raise FatalStageError("publish refused: noncommercial visual")


def write_approval(job: Job, report: dict) -> Path:
    final = job.dir / "final.mp4"
    if report.get("verdict") != "PASS":
        raise ValueError("approve refused: QA verdict is not PASS")
    if not final.is_file():
        raise ValueError("approve refused: missing final.mp4")
    current = video_hash(final)
    if current != report.get("video_hash"):
        raise ValueError("approve refused: final.mp4 changed since QA")
    path = job.dir / "approval.json"
    path.write_text(json.dumps({
        "video_hash": current,
        "report_line": report.get("line"),
        "approved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }, indent=2), encoding="utf-8")
    return path
