from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any

from studio.jobs import Job
from studio.pipeline import FatalStageError, RunContext
from studio.publish.gates import assert_cap, assert_gates, assert_inputs, assert_role
from studio.publish.limits import load_publish, zone
from studio.publish.queue import record_post
from studio.publish.redact import install, redact
from studio.publish.storage import open_storage

log = logging.getLogger("studio.publish")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read(job: Job) -> dict[str, Any]:
    path = job.dir / "publish.json"
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _write(job: Job, payload: dict[str, Any]) -> None:
    (job.dir / "publish.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _remember(ctx: RunContext, job: Job, media_id: str, published_at: str, tzname: str) -> None:
    try:
        from studio.analytics.store import remember_post

        remember_post(ctx.cfg.path("db"), job, media_id, published_at, tzname)
    except Exception as exc:
        log.warning("post_index_failed", extra={"error": type(exc).__name__})


def _publish_once(client: Any, container_id: str) -> str:
    try:
        return str(client.media_publish(container_id))
    except Exception as exc:
        if client.status(container_id) == "PUBLISHED":
            found = client.find_media(container_id)
            if found:
                log.warning("publish_recovered", extra={"error": type(exc).__name__})
                return str(found)
        raise FatalStageError(f"publish failed: {exc}") from exc


def execute(job: Job, ctx: RunContext, client: Any) -> dict[str, str]:
    install()
    limits = load_publish(ctx.cfg)
    assert_inputs(job)
    assert_gates(job)
    held = _read(job)
    if held.get("status") == "held" and str(held.get("privacy") or "") in {"private", "unlisted"}:
        log.info("publish_held", extra={"job_id": job.id, "privacy": held.get("privacy")})
        return {"publish": "publish.json"}
    if ctx.dry_run:
        _write(job, {
            "status": "dry_run",
            "container_id": None,
            "media_id": None,
            "permalink": None,
            "created_at": _now(),
            "published_at": None,
            "writes": 0,
        })
        log.info("publish_dry_run", extra={"auth": redact(os.environ.get("INSTAGRAM_ACCESS_TOKEN", ""))})
        return {"publish": "publish.json"}
    assert_role(job)
    assert_cap(ctx.cfg, job)
    storage = None
    try:
        record = _read(job)
        caption = (job.dir / "caption.txt").read_text(encoding="utf-8")
        container_id = record.get("container_id")
        video_url = ""
        cover_url = ""
        if not container_id and str(limits.get("login") or "instagram") != "facebook":
            storage = open_storage(limits, ctx.cfg.home / ".env")
            video_url = storage.put(job.dir / "final.mp4")
            cover_url = storage.put(job.dir / "cover.jpg")
        if not container_id:
            container_id = client.create_reel(job.dir / "final.mp4", job.dir / "cover.jpg", caption, video_url, cover_url)
            record = {"status": "container", "container_id": container_id, "created_at": _now(), "media_id": None}
            _write(job, record)
        status = client.poll(container_id)
        if status == "ERROR":
            raise FatalStageError("publish blocked: container ERROR")
        if status == "EXPIRED":
            raise FatalStageError("publish blocked: container EXPIRED (24h)")
        if status == "PUBLISHED":
            media_id = client.find_media(container_id)
        elif status == "FINISHED":
            media_id = _publish_once(client, container_id)
        else:
            raise FatalStageError(f"publish blocked: container {status}")
        text = str(limits.get("first_comment_text") or "").strip()
        if limits.get("first_comment") and text:
            client.comment(media_id, text)
        published_at = _now()
        payload = {
            "status": "published",
            "container_id": container_id,
            "media_id": media_id,
            "permalink": client.permalink(media_id),
            "created_at": record.get("created_at") or published_at,
            "published_at": published_at,
            "login": limits.get("login"),
        }
        _write(job, payload)
        day = datetime.now(zone(str(limits.get("timezone") or "UTC"))).date().isoformat()
        record_post(ctx.cfg.path("db"), job.id, day, published_at)
        _remember(ctx, job, media_id, published_at, str(limits.get("timezone") or "UTC"))
        log.info("publish_done", extra={"job_id": job.id, "media_id": media_id})
        return {"publish": "publish.json"}
    finally:
        if storage is not None:
            storage.delete_all()
