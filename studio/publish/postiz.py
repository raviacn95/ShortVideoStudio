"""Send a finished video to Instagram through a self-hosted Postiz.

Without --allow-live a job is only saved as a Postiz draft, so nothing becomes public by accident.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Callable

from studio.jobs import Job
from studio.pipeline import FatalStageError, RunContext
from studio.publish.gates import assert_cap, assert_gates, assert_inputs
from studio.publish.limits import load_publish, zone
from studio.publish.queue import record_post
from studio.publish.run import _now, _read, _remember, _write
from studio.publish.tokens import load_env_file

LOCAL = "http://localhost:4007"
SENT = {"queued", "published"}
Send = Callable[[str, str, dict, Any], Any]


def multipart(video: Path) -> tuple[str, bytes]:
    boundary = uuid.uuid4().hex
    head = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{video.name}\"\r\n"
            "Content-Type: video/mp4\r\n\r\n")
    return (f"multipart/form-data; boundary={boundary}",
            head.encode("utf-8") + video.read_bytes() + f"\r\n--{boundary}--\r\n".encode("ascii"))


def http(method: str, url: str, headers: dict, body: Any) -> Any:
    if isinstance(body, Path):
        headers = {**headers}
        headers["Content-Type"], body = multipart(body)
    elif body is not None:
        headers = {**headers, "Content-Type": "application/json"}
        body = json.dumps(body).encode("utf-8")
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=600) as response:
            return json.loads(response.read() or b"null")
    except urllib.error.HTTPError as error:
        detail = error.read()[:400].decode("utf-8", "replace")
        raise FatalStageError(f"Postiz refused ({error.code}): {detail}") from None
    except urllib.error.URLError as error:
        raise FatalStageError(f"cannot reach Postiz at {url}: {error.reason}") from None


def post_body(kind: str, channel: dict, media: dict, caption: str) -> dict[str, Any]:
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    settings = {"__type": channel["identifier"], "post_type": "post", "made_with_ai": True}
    return {"type": kind, "date": now, "shortLink": False, "tags": [], "posts": [{
        "integration": {"id": channel["id"]},
        "value": [{"content": caption, "image": [{"id": media["id"], "path": media["path"]}]}],
        "settings": settings}]}


def require_public(url: str) -> None:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or parts.hostname in {None, "localhost", "127.0.0.1", "::1"}:
        raise FatalStageError(
            f"Instagram downloads the video from Postiz, so POSTIZ_URL must be a public https address, not {url}")


class Postiz:
    def __init__(self, url: str, key: str, send: Send | None = None) -> None:
        self.url = url.rstrip("/")
        self.api = f"{self.url}/api/public/v1"
        self.headers = {"Authorization": key}
        self.send = send or http

    def channels(self) -> list[dict]:
        found = self.send("GET", f"{self.api}/integrations", self.headers, None)
        return [c for c in found
                if str(c.get("identifier", "")).startswith("instagram") and not c.get("disabled")]

    def channel(self, account: str) -> dict:
        channels = self.channels()
        wanted = account.lstrip("@").lower()
        for c in channels:
            if wanted in {str(c.get("name", "")).lower(), str(c.get("profile", "")).lower()}:
                return c
        names = ", ".join(c["name"] for c in channels) or "none"
        raise FatalStageError(f"no Instagram account {account!r} in Postiz; connected: {names}")

    def post(self, kind: str, account: str, video: Path, caption: str) -> str:
        channel = self.channel(account)
        media = self.send("POST", f"{self.api}/upload", self.headers, video)
        created = self.send("POST", f"{self.api}/posts", self.headers, post_body(kind, channel, media, caption))
        return str(created[0]["postId"])

    def lookup(self, post_id: str) -> dict:
        now = dt.datetime.now(dt.timezone.utc)
        window = urllib.parse.urlencode({
            "startDate": (now - dt.timedelta(days=1)).isoformat(timespec="seconds"),
            "endDate": (now + dt.timedelta(days=1)).isoformat(timespec="seconds")})
        found = self.send("GET", f"{self.api}/posts?{window}", self.headers, None)
        return next((p for p in found.get("posts", []) if str(p.get("id")) == post_id), {})

    def wait(self, post_id: str, interval: int, timeout: int) -> dict:
        found: dict = {}
        for attempt in range(timeout // interval + 1):
            if attempt:
                time.sleep(interval)
            found = self.lookup(post_id)
            if found.get("state") in {"PUBLISHED", "ERROR"}:
                break
        return found


def _setting(name: str, fallback: Any = "") -> str:
    value = str(os.environ.get(name) or fallback or "").strip()
    if not value:
        raise FatalStageError(f"publish refused: set {name} in .env")
    return value


def _confirm(job: Job, ctx: RunContext, client: Postiz, record: dict, limits: dict) -> None:
    found = client.wait(record["post_id"], int(limits.get("poll_interval_s", 60)),
                        int(limits.get("poll_timeout_s", 300)))
    state = found.get("state")
    if state == "ERROR":
        _write(job, {**record, "status": "error"})
        raise FatalStageError(f"Postiz could not publish: {found.get('error')}")
    if state != "PUBLISHED":
        raise FatalStageError(f"sent to Postiz but not confirmed yet: check {client.url} before sending again")
    published_at = _now()
    media_id = str(found.get("releaseId") or "")
    _write(job, {**record, "status": "published", "media_id": media_id,
                 "permalink": found.get("releaseURL"), "published_at": published_at})
    _remember(ctx, job, media_id, published_at, str(limits.get("timezone") or "UTC"))


def execute(job: Job, ctx: RunContext) -> dict[str, str]:
    load_env_file(ctx.cfg.home / ".env")
    limits = load_publish(ctx.cfg)
    assert_inputs(job)
    assert_gates(job)
    if _read(job).get("status") in SENT:
        raise FatalStageError("publish refused: job already sent to Postiz")
    record = {"provider": "postiz", "created_at": _now(), "media_id": None, "permalink": None, "published_at": None}
    if ctx.dry_run:
        _write(job, {**record, "status": "dry_run"})
        return {"publish": "publish.json"}
    live = bool(job.params.get("allow_live"))
    url = os.environ.get("POSTIZ_URL") or LOCAL
    key = _setting("POSTIZ_API_KEY")
    account = _setting("POSTIZ_ACCOUNT", limits.get("account"))
    if live:
        require_public(url)
        assert_cap(ctx.cfg, job)
    client = Postiz(url, key)
    caption = (job.dir / "caption.txt").read_text(encoding="utf-8").strip()
    post_id = client.post("now" if live else "draft", account, job.dir / "final.mp4", caption)
    record = {**record, "post_id": post_id, "account": account, "status": "queued" if live else "draft"}
    _write(job, record)
    if live:
        day = dt.datetime.now(zone(str(limits.get("timezone") or "UTC"))).date().isoformat()
        record_post(ctx.cfg.path("db"), job.id, day, _now())
        _confirm(job, ctx, client, record, limits)
    return {"publish": "publish.json"}
