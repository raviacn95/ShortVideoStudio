from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

log = logging.getLogger("studio.visuals")

ALLOWED = {"pexels", "pixabay"}
_UA = "ShortVideoStudio/1.0 (local stock video)"


@dataclass(frozen=True)
class StockClip:
    url: str
    source: str
    license: str
    creator: str
    page: str
    title: str
    width: int
    height: int
    duration: float
    motion: float | None = None

    @property
    def commercial_use(self) -> bool:
        return (
            self.license in ALLOWED
            and min(self.width, self.height) >= 1080
            and self.height > self.width
            and self.duration >= 5
            and self.url.startswith("https://")
        )


_STOP = {"the", "a", "an", "in", "on", "of", "and", "with", "under", "above", "from", "that", "this", "into"}


def clip_query(beat: dict[str, Any]) -> str:
    visual = " ".join(str(beat.get("visual_query") or beat.get("visual_prompt") or "").split())
    if visual:
        return visual
    return " ".join(str(beat.get("line") or "story").split()[:8])


def object_terms(query: str) -> list[str]:
    words = ["".join(ch for ch in word.lower() if ch.isalpha()) for word in query.split()]
    return [word for word in words if len(word) > 3 and word not in _STOP]


def matches_object(title: str, query: str) -> bool:
    blob = title.lower()
    terms = object_terms(query)
    return bool(terms) and any(term in blob for term in terms)


def pick_clip(hits: list[StockClip], query: str) -> StockClip | None:
    matched = [hit for hit in hits if matches_object(hit.title, query)]
    pool = matched or list(hits)
    if not pool:
        return None
    return max(pool, key=lambda hit: hit.height)


def prefer_motion(
    hits: list[StockClip],
    query: str,
    energy: dict[str, float] | None = None,
    *,
    lo: float = 0.6,
    hi: float = 14.0,
) -> StockClip | None:
    if not energy:
        return pick_clip(hits, query)
    matched = [hit for hit in hits if matches_object(hit.title, query)]
    pool = matched or list(hits)
    if not pool:
        return None

    def key(hit: StockClip) -> tuple[bool, float, int]:
        motion = energy.get(hit.url, hit.motion if hit.motion is not None else -1.0)
        return (lo <= motion <= hi, motion, hit.height)

    return max(pool, key=key)


def motion_energy(path: Path) -> float:
    """Mean absolute frame difference. 0 means static or unreadable."""
    ff = shutil.which("ffmpeg")
    if ff is None or not path.is_file():
        return 0.0
    try:
        proc = subprocess.run(
            [
                ff, "-v", "error", "-t", "6", "-i", str(path), "-an",
                "-vf", "fps=4,scale=270:-2,tblend=all_mode=difference,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-",
                "-f", "null", "-",
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        log.warning("motion_energy_failed", extra={"path": path.name, "error": str(exc)})
        return 0.0
    vals = [float(item) for item in re.findall(r"YAVG=([\d.]+)", (proc.stdout or "") + (proc.stderr or ""))][1:]
    if not vals:
        return 0.0
    return sum(vals) / len(vals)


def search_clips(query: str, pexels_key: str = "", pixabay_key: str = "") -> list[StockClip]:
    pexels_key = pexels_key or os.environ.get("PEXELS_API_KEY", "")
    pixabay_key = pixabay_key or os.environ.get("PIXABAY_API_KEY", "")
    hits: list[StockClip] = []
    if pexels_key.strip():
        url = "https://api.pexels.com/videos/search?" + urllib.parse.urlencode({"query": query, "orientation": "portrait", "per_page": "15"})
        hits.extend(parse_pexels_videos(_get(url, {"Authorization": pexels_key.strip()})))
    if pixabay_key.strip():
        url = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode({"key": pixabay_key.strip(), "q": query, "per_page": "15"})
        hits.extend(parse_pixabay_videos(_get(url, {})))
    return [hit for hit in hits if hit.commercial_use]


def parse_pexels_videos(body: dict[str, Any]) -> list[StockClip]:
    clips = []
    for video in body.get("videos") or []:
        duration = float(video.get("duration") or 0)
        files = video.get("video_files") or []
        portrait = [item for item in files if int(item.get("height") or 0) > int(item.get("width") or 0)]
        if not portrait:
            continue
        chosen = max(portrait, key=lambda item: int(item.get("height") or 0))
        link = str(chosen.get("link") or "")
        if not link.startswith("https://"):
            continue
        clips.append(StockClip(
            url=link,
            source="pexels",
            license="pexels",
            creator=str((video.get("user") or {}).get("name") or ""),
            page=str(video.get("url") or ""),
            title=str(video.get("alt") or ""),
            width=int(chosen.get("width") or 0),
            height=int(chosen.get("height") or 0),
            duration=duration,
        ))
    return clips


def parse_pixabay_videos(body: dict[str, Any]) -> list[StockClip]:
    clips = []
    for hit in body.get("hits") or []:
        duration = float(hit.get("duration") or 0)
        videos = hit.get("videos") or {}
        chosen = None
        for item in videos.values():
            if not isinstance(item, dict):
                continue
            if int(item.get("height") or 0) > int(item.get("width") or 0):
                chosen = item
                break
        if chosen is None:
            continue
        link = str(chosen.get("url") or "")
        if not link.startswith("https://"):
            continue
        clips.append(StockClip(
            url=link,
            source="pixabay",
            license="pixabay",
            creator=str(hit.get("user") or ""),
            page=str(hit.get("pageURL") or ""),
            title=str(hit.get("tags") or ""),
            width=int(chosen.get("width") or 0),
            height=int(chosen.get("height") or 0),
            duration=duration,
        ))
    return clips


def _get(url: str, headers: dict[str, str]) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": _UA, **headers})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data if isinstance(data, dict) else {}
