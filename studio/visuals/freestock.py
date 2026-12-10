from __future__ import annotations

import json
import urllib.parse
from functools import lru_cache
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

FREE = {"cc0", "pdm", "pexels"}
_UA = "ShortVideoStudio/1.0 (local stock stills)"
_DOWNLOAD_TIMEOUT_S = 15  # a stalled image host should cost one beat seconds, not half a minute


@dataclass(frozen=True)
class StockStill:
    url: str
    source: str
    license: str
    creator: str
    page: str
    title: str = ""
    commercial_use: bool = True

    def credit(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "license": self.license,
            "creator": self.creator,
            "page": self.page,
            "commercial_use": self.commercial_use,
        }


_SKIP = ("kiteboard", "kitesurf", "kylix", "eagle", "raven", "monkey", "weapon", "blood")


def search_stills(query: str, key: str = "") -> list[StockStill]:
    words = query.split()
    options = [query]
    if len(words) > 3:
        options.append(" ".join(words[-3:]))
    for text in options:
        ranked = rank_stills(_search(text, key), text)
        matched = [hit for hit in ranked if _score(hit, text) > 0]
        if matched:
            return matched
    return []


def rank_stills(hits: list[StockStill], query: str) -> list[StockStill]:
    return sorted(hits, key=lambda hit: _score(hit, query), reverse=True)


def _score(hit: StockStill, query: str) -> int:
    blob = f"{hit.title} {hit.page}".lower()
    if any(word in blob for word in _SKIP):
        return -10
    keys = [word for word in query.lower().split() if len(word) > 2]
    return sum(1 for word in keys if word in blob)


def _search(query: str, key: str) -> list[StockStill]:
    return list(_search_cached(query, key))


@lru_cache(maxsize=256)
def _search_cached(query: str, key: str) -> tuple[StockStill, ...]:
    """One network search per distinct query per process; errors are not cached."""
    hits: list[StockStill] = []
    if key.strip():
        hits.extend(_pexels(query, key.strip()))
    hits.extend(_openverse(query))
    return tuple(h for h in hits if h.license.lower() in FREE and h.url.startswith("https://"))


def pinned_still(spec: dict[str, Any]) -> StockStill | None:
    url = str(spec.get("url") or "")
    license_name = str(spec.get("license") or "").lower()
    if not url.startswith("https://") or license_name not in FREE:
        return None
    return StockStill(
        url=url,
        source=str(spec.get("source") or "openverse"),
        license=license_name,
        creator=str(spec.get("creator") or ""),
        page=str(spec.get("page") or ""),
        title=str(spec.get("title") or ""),
    )


def save_pinned(spec: dict[str, Any], dest: Path) -> StockStill:
    hit = pinned_still(spec)
    if hit is None:
        raise OSError("pinned still is missing a free commercial image")
    _download(hit.url, dest)
    if not dest.is_file() or dest.stat().st_size <= 32:
        raise OSError("empty pinned still")
    return hit


def save_still(query: str, dest: Path, key: str = "", used: set[str] | None = None) -> StockStill:
    """Download the best free still for query. URLs in ``used`` are skipped and the pick is added to it."""
    last = "no free commercial image"
    for hit in search_stills(query, key):
        if used is not None and hit.url in used:
            last = "every match already used"
            continue
        try:
            _download(hit.url, dest)
        except OSError as exc:
            last = str(exc)
            continue
        if dest.is_file() and dest.stat().st_size > 32:
            if used is not None:
                used.add(hit.url)
            return hit
        last = "empty file"
    raise OSError(last)


def parse_pexels(body: dict[str, Any]) -> list[StockStill]:
    hits = []
    for photo in body.get("photos") or []:
        src = (photo.get("src") or {}).get("large") or (photo.get("src") or {}).get("original") or ""
        if not src:
            continue
        hits.append(StockStill(
            url=str(src),
            source="pexels",
            license="pexels",
            creator=str(photo.get("photographer") or ""),
            page=str(photo.get("url") or ""),
            title=str(photo.get("alt") or ""),
        ))
    return hits


def parse_openverse(body: dict[str, Any]) -> list[StockStill]:
    hits = []
    for row in body.get("results") or []:
        license_name = str(row.get("license") or "").lower()
        url = str(row.get("url") or "")
        if license_name not in FREE or not url.startswith("https://"):
            continue
        hits.append(StockStill(
            url=url,
            source="openverse",
            license=license_name,
            creator=str(row.get("creator") or ""),
            page=str(row.get("foreign_landing_url") or ""),
            title=str(row.get("title") or ""),
        ))
    return hits


def _pexels(query: str, key: str) -> list[StockStill]:
    url = "https://api.pexels.com/v1/search?" + urllib.parse.urlencode(
        {"query": query, "orientation": "portrait", "per_page": "15"}
    )
    return parse_pexels(_get(url, {"Authorization": key}))


def _openverse(query: str) -> list[StockStill]:
    url = "https://api.openverse.org/v1/images/?" + urllib.parse.urlencode(
        {"q": query, "license": "cc0,pdm", "page_size": "15"}
    )
    return parse_openverse(_get(url, {"User-Agent": _UA}))


def _get(url: str, headers: dict[str, str]) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": _UA, **headers})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data if isinstance(data, dict) else {}


def _download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": _UA})
    with urllib.request.urlopen(req, timeout=_DOWNLOAD_TIMEOUT_S) as resp, dest.open("wb") as out:
        out.write(resp.read())
