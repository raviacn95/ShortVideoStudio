from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from studio.publish.graph import IgError
from studio.publish.redact import redact
from studio.publish.tokens import load_env_file

_METRICS = "views,reach,likes,comments,shares,saved,ig_reels_avg_watch_time"
_MAP = {
    "views": "views",
    "reach": "reach",
    "likes": "likes",
    "comments": "comments",
    "shares": "shares",
    "saved": "saves",
    "ig_reels_avg_watch_time": "avg_watch_time",
}


class GraphInsights:
    def __init__(self, env_path: Path, configs_home: Path) -> None:
        load_env_file(env_path)
        self.token = os.environ.get("INSTAGRAM_ACCESS_TOKEN", "")
        self.ig_user = os.environ.get("INSTAGRAM_IG_USER_ID", "")
        limits = {}
        publish_yaml = configs_home / "publish.yaml"
        if publish_yaml.is_file():
            import yaml
            limits = yaml.safe_load(publish_yaml.read_text(encoding="utf-8")) or {}
        else:
            limits = {}
        self.host = str(limits.get("host_instagram") or "https://graph.instagram.com")
        self.version = str(limits.get("api_version_instagram") or "v25.0")
        self._followers: float | None = None

    def metrics(self, media_id: str) -> dict[str, Any]:
        url = f"{self.host}/{self.version}/{media_id}/insights?metric={_METRICS}&period=lifetime"
        payload = self._get(url)
        values = {name: None for name in _MAP.values()}
        for item in payload.get("data") or []:
            key = _MAP.get(str(item.get("name")))
            if not key:
                continue
            series = item.get("values") or []
            if series:
                values[key] = series[0].get("value")
        values["followers"] = self.followers()
        return values

    def followers(self) -> float | None:
        if self._followers is not None or not self.ig_user:
            return self._followers
        payload = self._get(f"{self.host}/{self.version}/{self.ig_user}?fields=followers_count")
        raw = payload.get("followers_count")
        self._followers = float(raw) if raw else None
        return self._followers

    def _get(self, url: str) -> dict[str, Any]:
        req = urllib.request.Request(url, method="GET")
        req.add_header("Authorization", "Bearer " + self.token)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raw = redact(exc.read().decode("utf-8", errors="replace"))
            rate = exc.code == 429 or "rate" in raw.lower()
            raise IgError(f"insights http {exc.code}", retryable=rate or exc.code >= 500, rate_limit=rate) from None
