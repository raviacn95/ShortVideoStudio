from __future__ import annotations

import json
import os
from datetime import datetime

from studio.config import Config
from studio.jobs import Job
from studio.pipeline import FatalStageError
from studio.publish.limits import load_publish, zone
from studio.publish.queue import count_posts_on
from studio.qa.approve import assert_publishable, video_hash


def assert_inputs(job: Job) -> None:
    missing = [name for name in ("final.mp4", "cover.jpg", "caption.txt", "approval.json", "report.json") if not (job.dir / name).is_file()]
    if missing:
        raise FatalStageError(f"publish refused: missing {', '.join(missing)}")


def assert_gates(job: Job) -> None:
    assert_publishable(job)
    report = json.loads((job.dir / "report.json").read_text(encoding="utf-8"))
    if report.get("verdict") != "PASS":
        raise FatalStageError("publish refused: QA verdict is not PASS")
    current = video_hash(job.dir / "final.mp4")
    if report.get("video_hash") != current:
        raise FatalStageError("publish refused: final.mp4 changed since QA")
    path = job.dir / "publish.json"
    if path.is_file():
        prior = json.loads(path.read_text(encoding="utf-8"))
        if prior.get("status") == "published" and prior.get("media_id"):
            raise FatalStageError("publish refused: job already published")


def assert_role(job: Job) -> None:
    role = os.environ.get("IG_ACCOUNT_ROLE", "")
    if role != "test" and not job.params.get("allow_live"):
        raise FatalStageError("publish refused: set IG_ACCOUNT_ROLE=test or pass --allow-live")


def assert_cap(cfg: Config, job: Job) -> None:
    limits = load_publish(cfg)
    cap = int(limits.get("max_posts_per_day", 2))
    day = datetime.now(zone(str(limits.get("timezone") or "UTC"))).date().isoformat()
    used = count_posts_on(cfg.path("db"), day)
    if used >= cap:
        raise FatalStageError(f"publish refused: daily cap {cap} reached")
