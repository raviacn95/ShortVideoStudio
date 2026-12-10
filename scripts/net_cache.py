"""Polite, cached downloads: disk cache, per-host spacing, and backoff that obeys Retry-After.

    from net_cache import fetch
    data = fetch(url, cache_dir)          # second call for the same URL reads the disk, no request

Built after Wikimedia answered a burst of downloads with HTTP 429 and a wrong guess at a transcode URL cost minutes.
Rules: 401/403/404/410 are never retried (they will not change); 429 and 5xx wait Retry-After (capped) or back off
exponentially; consecutive requests to one host are spaced; the User-Agent names the tool, never a person.
"""
from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable

USER_AGENT = "ShortVideoStudio-asset-fetch/1.0 (educational reel tool)"
NO_RETRY = {400, 401, 403, 404, 410}
RETRY_AFTER_CAP_S = 120.0
_last_hit: dict[str, float] = {}


class FetchError(RuntimeError):
    """The URL could not be fetched; the message says why and whether retrying could help."""


def _key(url: str) -> str:
    return hashlib.sha1(url.encode("utf-8")).hexdigest()


def cached_path(url: str, cache_dir: Path) -> Path:
    return Path(cache_dir) / f"{_key(url)}.bin"


def _backoff(attempt: int, retry_after: str | None) -> float:
    if retry_after and retry_after.strip().isdigit():
        return min(float(retry_after), RETRY_AFTER_CAP_S)
    return min(5.0 * 2 ** attempt, RETRY_AFTER_CAP_S)


def fetch(url: str, cache_dir: Path, *, ttl_days: float = 30.0, min_gap_s: float = 2.0, tries: int = 4,
          headers: dict[str, str] | None = None, timeout: float = 180.0, refresh: bool = False,
          opener: Callable = urllib.request.urlopen, sleep: Callable[[float], None] = time.sleep,
          clock: Callable[[], float] = time.time) -> bytes:
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    body, meta = cached_path(url, cache_dir), cached_path(url, cache_dir).with_suffix(".json")
    if not refresh and body.exists() and meta.exists():
        try:
            age_days = (clock() - json.loads(meta.read_text("utf-8"))["fetched_at"]) / 86400
        except (ValueError, KeyError):
            age_days = ttl_days + 1
        if age_days <= ttl_days:
            return body.read_bytes()

    host = urllib.parse.urlsplit(url).netloc
    last_error = "no attempt made"
    for attempt in range(tries):
        gap = min_gap_s - (clock() - _last_hit.get(host, 0.0))
        if gap > 0:
            sleep(gap)
        _last_hit[host] = clock()
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
        try:
            with opener(request, timeout=timeout) as response:
                data = response.read()
        except urllib.error.HTTPError as error:
            if error.code in NO_RETRY:
                raise FetchError(f"HTTP {error.code} for {url}: will not change, so not retried") from error
            last_error = f"HTTP {error.code}"
            sleep(_backoff(attempt, error.headers.get("Retry-After") if error.headers else None))
            continue
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            last_error = f"network error: {error}"
            sleep(_backoff(attempt, None))
            continue
        body.write_bytes(data)
        meta.write_text(json.dumps({"url": url, "fetched_at": clock(), "bytes": len(data)}), "utf-8")
        return data
    raise FetchError(f"gave up on {url} after {tries} tries ({last_error})")
