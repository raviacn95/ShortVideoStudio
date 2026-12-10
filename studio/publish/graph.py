from __future__ import annotations

import json
import os
import random
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from studio.pipeline import FatalStageError
from studio.publish.redact import install, redact, track
from studio.publish.tokens import load_env_file

_RETRYABLE = {429, 500, 502, 503, 504}


class IgError(Exception):
    def __init__(self, message: str, *, retryable: bool = False, rate_limit: bool = False) -> None:
        super().__init__(redact(message))
        self.retryable = retryable
        self.rate_limit = rate_limit


class GraphClient:
    def __init__(self, limits: dict[str, Any], env_path: Path) -> None:
        install()
        load_env_file(env_path)
        self.limits = limits
        self.login = str(limits.get("login") or "instagram")
        self.token = os.environ.get("INSTAGRAM_ACCESS_TOKEN", "")
        self.ig_user = os.environ.get("INSTAGRAM_IG_USER_ID", "")
        if not self.token or not self.ig_user:
            raise FatalStageError("publish refused: INSTAGRAM_ACCESS_TOKEN and INSTAGRAM_IG_USER_ID are required")

    def _host(self) -> tuple[str, str]:
        if self.login == "facebook":
            return str(self.limits["host_facebook"]), str(self.limits["api_version_facebook"])
        return str(self.limits["host_instagram"]), str(self.limits["api_version_instagram"])

    def create_reel(self, video: Path, cover: Path, caption: str, video_url: str = "", cover_url: str = "") -> str:
        host, version = self._host()
        url = f"{host}/{version}/{self.ig_user}/media"
        share = "true" if self.limits.get("share_to_feed", True) else "false"
        if cover_url:
            track(cover_url)
        if video_url:
            track(video_url)
        body: dict[str, Any] = {
            "media_type": "REELS",
            "caption": caption,
            "share_to_feed": share,
            "cover_url": cover_url,
        }
        if self.limits.get("thumb_offset_ms") is not None:
            body["thumb_offset"] = int(self.limits["thumb_offset_ms"])
        if self.limits.get("ai_label") and "AI-generated" in caption:
            body["is_ai_generated"] = "true"
        if self.login == "facebook":
            body.pop("cover_url", None)
            body["upload_type"] = "resumable"
            created = self._request("POST", url, body)
            cid = str(created["id"])
            self._upload(str(created.get("uri") or f"{self.limits['upload_host']}/ig-api-upload/{version}/{cid}"), video)
            return cid
        if not video_url:
            raise FatalStageError("publish refused: Instagram Login needs a presigned video URL")
        body["video_url"] = video_url
        created = self._request("POST", url, body)
        return str(created["id"])

    def _upload(self, url: str, video: Path, content_type: str = "") -> None:
        data = video.read_bytes()
        req = urllib.request.Request(url, data=data, method="POST")
        req.add_header("Authorization", "OAuth " + self.token)
        req.add_header("offset", "0")
        req.add_header("file_size", str(len(data)))
        if content_type:
            req.add_header("Content-Type", content_type)
        if self._send(req, publish=False).get("success") is False:
            raise IgError("instagram upload failed")

    def status(self, container_id: str) -> str:
        host, version = self._host()
        url = f"{host}/{version}/{container_id}?fields=status_code"
        payload = self._request("GET", url, None)
        return str(payload.get("status_code") or "")

    def poll(self, container_id: str) -> str:
        deadline = time.monotonic() + float(self.limits.get("poll_timeout_s", 300))
        interval = float(self.limits.get("poll_interval_s", 60))
        while True:
            code = self.status(container_id)
            if code in {"FINISHED", "ERROR", "EXPIRED", "PUBLISHED"}:
                return code
            if time.monotonic() >= deadline:
                raise FatalStageError("publish blocked: container poll timeout")
            time.sleep(min(interval, max(0.0, deadline - time.monotonic())))

    def media_publish(self, container_id: str) -> str:
        host, version = self._host()
        url = f"{host}/{version}/{self.ig_user}/media_publish"
        payload = self._request("POST", url, {"creation_id": container_id}, publish=True)
        return str(payload["id"])

    def find_media(self, container_id: str) -> str:
        host, version = self._host()
        url = f"{host}/{version}/{self.ig_user}/media?fields=id,permalink&limit=5"
        payload = self._request("GET", url, None)
        items = payload.get("data") or []
        if not items:
            raise FatalStageError(f"publish blocked: container {container_id} published but no recent media")
        return str(items[0]["id"])

    def permalink(self, media_id: str) -> str:
        host, version = self._host()
        payload = self._request("GET", f"{host}/{version}/{media_id}?fields=permalink", None)
        return str(payload.get("permalink") or "")

    def comment(self, media_id: str, message: str) -> None:
        host, version = self._host()
        self._request("POST", f"{host}/{version}/{media_id}/comments", {"message": message})

    def refresh(self) -> dict[str, Any]:
        url = "https://graph.instagram.com/refresh_access_token?grant_type=ig_refresh_token"
        return self._request("GET", url, None)

    def _request(self, method: str, url: str, body: dict[str, Any] | None, *, publish: bool = False) -> dict[str, Any]:
        delay = 1.0
        last: IgError | None = None
        for attempt in range(3):
            try:
                return self._once(method, url, body, publish=publish)
            except IgError as exc:
                last = exc
                if publish or not (exc.retryable or exc.rate_limit) or attempt == 2:
                    raise
                time.sleep(delay + random.random() * delay)
                delay = min(60.0, delay * 2)
        raise last or IgError("instagram request failed")

    def _once(self, method: str, url: str, body: dict[str, Any] | None, *, publish: bool) -> dict[str, Any]:
        data = None if body is None else json.dumps(body).encode("utf-8")
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Authorization", "Bearer " + self.token)
        if data is not None:
            req.add_header("Content-Type", "application/json")
        return self._send(req, publish=publish)

    def _send(self, req: urllib.request.Request, *, publish: bool) -> dict[str, Any]:
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = resp.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", errors="replace")
            self._raise_http(exc.code, raw)
        payload = json.loads(raw) if raw else {}
        if isinstance(payload, dict) and payload.get("error"):
            self._raise_body(payload["error"])
        return payload

    def _raise_http(self, code: int, raw: str) -> None:
        message = redact(raw)[:300]
        try:
            body = json.loads(raw)
        except json.JSONDecodeError:
            body = {}
        if isinstance(body, dict) and body.get("error"):
            self._raise_body(body["error"], http=code)
        rate = code == 429
        retryable = code in _RETRYABLE
        raise IgError(f"instagram http {code}: {message}", retryable=retryable and not False, rate_limit=rate)

    def _raise_body(self, error: dict[str, Any], http: int = 400) -> None:
        code = error.get("code")
        kind = error.get("type") or error.get("error_subcode") or ""
        text = redact(str(error.get("message") or ""))
        rate = http == 429 or "rate" in text.lower()
        retryable = bool(error.get("is_transient")) or http in _RETRYABLE or rate
        raise IgError(f"instagram {code} {kind}: {text}", retryable=retryable, rate_limit=rate)
