"""Post the same Reel to the linked Facebook Page (Meta does not share it there for an API post).

Runs after Instagram succeeds. A failure before the final publish call can be retried by running publish
again; once that call has been made, an unconfirmed result is never resent, to avoid a double post.
"""
from __future__ import annotations

import os
import time
import urllib.parse

from studio.jobs import Job
from studio.pipeline import FatalStageError
from studio.publish.graph import GraphClient
from studio.publish.redact import redact
from studio.publish.run import _read, _write

UPLOAD_HOST = "rupload.facebook.com"


def wants_page(limits: dict) -> bool:
    return bool(limits.get("facebook_page")) and str(limits.get("login")) == "facebook"


def page_id() -> str:
    value = os.environ.get("FACEBOOK_PAGE_ID", "").strip()
    if not value:
        raise FatalStageError("publish refused: FACEBOOK_PAGE_ID is not set; run `publish connect` first")
    return value


def awaiting_page(job: Job) -> bool:
    record = _read(job)
    return record.get("status") == "published" and (record.get("facebook") or {}).get("status") in {None, "error"}


def _note(job: Job, **facebook: str) -> None:
    _write(job, {**_read(job), "facebook": facebook})


def _upload(job: Job, client: GraphClient, reels: str, version: str) -> str:
    started = client._request("POST", reels, {"upload_phase": "start"})
    video_id = str(started["video_id"])
    url = str(started.get("upload_url") or f"https://{UPLOAD_HOST}/video-upload/{version}/{video_id}")
    if urllib.parse.urlsplit(url).hostname != UPLOAD_HOST:
        raise FatalStageError("Facebook returned an unexpected upload address")
    client._upload(url, job.dir / "final.mp4", content_type="application/octet-stream")
    return video_id


def _wait(client: GraphClient, url: str, limits: dict) -> str:
    interval = int(limits.get("poll_interval_s", 60))
    for attempt in range(int(limits.get("poll_timeout_s", 300)) // interval + 1):
        if attempt:
            time.sleep(interval)
        status = client._request("GET", url, None).get("status") or {}
        state = str((status.get("publishing_phase") or {}).get("publish_status") or "")
        if state in {"published", "error"} or status.get("video_status") == "error":
            return state if state == "published" else "error"
    return ""


def post_to_page(job: Job, limits: dict, client: GraphClient) -> None:
    host, version = client._host()
    reels = f"{host}/{version}/{page_id()}/video_reels"
    caption = (job.dir / "caption.txt").read_text(encoding="utf-8").strip()
    try:
        video_id = _upload(job, client, reels, version)
    except Exception as exc:
        _note(job, status="error", error=redact(str(exc))[:300])
        raise FatalStageError(
            f"Instagram is posted but Facebook failed (run publish again to retry): {redact(str(exc))}") from None
    _note(job, status="unconfirmed", video_id=video_id)
    finish = {"upload_phase": "finish", "video_id": video_id, "video_state": "PUBLISHED", "description": caption}
    if limits.get("ai_label") and "AI-generated" in caption:
        finish["is_ai_generated"] = True
    try:
        client._request("POST", reels, finish, publish=True)
        state = _wait(client, f"{host}/{version}/{video_id}?fields=status", limits)
    except Exception as exc:
        raise FatalStageError(
            f"Facebook not confirmed, check your Page before sending again: {redact(str(exc))}") from None
    if state == "error":
        _note(job, status="error", video_id=video_id)
        raise FatalStageError("Facebook rejected the Reel; Instagram is posted")
    if state != "published":
        raise FatalStageError("Facebook has not confirmed the Reel yet, check your Page before sending again")
    _note(job, status="published", video_id=video_id)
