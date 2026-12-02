from __future__ import annotations

import logging
import os
import random
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import yaml

from studio.config import Config
from studio.publish.graph import IgError
from studio.publish.redact import install, redact
from studio.analytics.store import all_posts, has_window, save_metric

log = logging.getLogger("studio.analytics")

_ORDER = ("7d", "72h", "24h")


def load_rules(cfg: Config) -> dict[str, Any]:
    path = cfg.configs_dir / "analytics.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8")) if path.is_file() else {}
    return data if isinstance(data, dict) else {}


def pull(client: Any, media_id: str) -> dict[str, Any]:
    delay = 1.0
    last: IgError | None = None
    for attempt in range(3):
        try:
            return client.metrics(media_id)
        except IgError as exc:
            last = exc
            if not exc.rate_limit or attempt == 2:
                raise
            time.sleep(delay + random.random() * delay)
            delay = min(60.0, delay * 2)
    raise last or IgError("insights failed")


def fetch_due(cfg: Config, client: Any, now: datetime | None = None) -> int:
    install()
    rules = load_rules(cfg)
    windows: dict[str, int] = dict(rules.get("windows_hours") or {"24h": 24, "72h": 72, "7d": 168})
    moment = now or datetime.now(timezone.utc)
    written = 0
    token = os.environ.get("INSTAGRAM_ACCESS_TOKEN", "")
    for post in all_posts(cfg.path("db")):
        published = datetime.fromisoformat(post["published_at"])
        if published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
        due = [name for name, hours in windows.items() if moment - published >= timedelta(hours=int(hours)) and not has_window(cfg.path("db"), post["media_id"], name)]
        if not due:
            continue
        values = pull(client, post["media_id"])
        fetched = moment.isoformat(timespec="seconds")
        for name in due:
            save_metric(cfg.path("db"), post["media_id"], name, fetched, values)
            written += 1
        log.info("analytics_fetch", extra={"media_id": post["media_id"], "windows": ",".join(due), "auth": redact(token)})
    return written
