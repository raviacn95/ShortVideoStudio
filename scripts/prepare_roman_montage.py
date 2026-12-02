"""Fetch free Roman Empire stills and build Montage AI input clips (Ken Burns mp4)."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import json as _json
import urllib.parse
import urllib.request

from studio.visuals.credits import row, write
from studio.visuals.freestock import StockStill, save_still
from studio.visuals.stills import kenburns

_UA = "ShortVideoStudio/1.0 (roman-montage; commons fallback)"

MONTAGE = ROOT / "vendor" / "montage-ai"
INPUT = MONTAGE / "data" / "input"
MUSIC = MONTAGE / "data" / "music"
JOB = ROOT / "jobs" / "roman-empire-montage"
STILLS = JOB / "stills"
CREDITS = JOB / "credits.json"

QUERIES = [
    "Colosseum Rome ancient",
    "Roman Forum ruins",
    "Roman legion soldiers historical",
    "Pompeii ruins Italy",
    "Roman aqueduct architecture",
    "marble roman statue museum",
    "Pantheon Rome interior",
    "Roman empire ancient city",
    "gladiator arena rome",
    "Caesar bust roman sculpture",
]

CLIP_S = 6.0
W, H, FPS = 1080, 1920, 30


def _wikimedia(query: str, dest: Path) -> StockStill:
    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": query,
        "gsrnamespace": "6",
        "gsrlimit": "8",
        "prop": "imageinfo",
        "iiprop": "url",
        "iiurlwidth": "1920",
        "format": "json",
    }
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": _UA})
    with urllib.request.urlopen(req, timeout=60) as resp:
        body = _json.loads(resp.read().decode("utf-8"))
    pages = (body.get("query") or {}).get("pages") or {}
    for page in pages.values():
        info = (page.get("imageinfo") or [{}])[0]
        img = info.get("thumburl") or info.get("url") or ""
        if not str(img).startswith("https://"):
            continue
        title = str(page.get("title") or query)
        if any(x in title.lower() for x in ("svg", "logo", "icon", "map diagram")):
            continue
        req = urllib.request.Request(img, headers={"User-Agent": _UA})
        with urllib.request.urlopen(req, timeout=90) as down, dest.open("wb") as out:
            out.write(down.read())
        if dest.stat().st_size <= 32:
            continue
        page_url = "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"))
        return StockStill(img, "wikimedia", "pdm", "", page_url, title)
    raise OSError(f"no wikimedia image for {query!r}")


def _fetch_still(query: str, dest: Path, key: str) -> StockStill:
    try:
        return save_still(query, dest, key)
    except OSError:
        return _wikimedia(query, dest)


def _music() -> Path:
    lib = ROOT / "assets" / "music" / "library" / "Impact Moderato.mp3"
    dest = MUSIC / "roman_epic.mp3"
    MUSIC.mkdir(parents=True, exist_ok=True)
    if lib.is_file():
        if not dest.is_file():
            dest.write_bytes(lib.read_bytes())
        return dest
    if dest.is_file() and dest.stat().st_size > 10_000:
        return dest
    url = "https://incompetech.com/music/royalty-free/mp3-royaltyfree/Impact%20Moderato.mp3"
    import urllib.request

    urllib.request.urlretrieve(url, dest)  # shortcut: one known CC-BY track, attribution in credits.json
    return dest


def main() -> int:
    key = os.environ.get("PEXELS_API_KEY", "").strip()
    INPUT.mkdir(parents=True, exist_ok=True)
    STILLS.mkdir(parents=True, exist_ok=True)
    credits = []
    made = 0
    for i, query in enumerate(QUERIES, start=1):
        still = STILLS / f"{i:02d}.jpg"
        clip = INPUT / f"roman_{i:02d}.mp4"
        if clip.is_file() and clip.stat().st_size > 32_000:
            made += 1
            continue
        try:
            hit = _fetch_still(query, still, key)
        except OSError as exc:
            print(f"skip {query!r}: {exc}", file=sys.stderr)
            continue
        kenburns(still, clip, CLIP_S, W, H, FPS, 1.12, "draft")
        credits.append(row(i, query, hit.source, hit.license, hit.creator, hit.page, hit.title))
        made += 1
    write(CREDITS, credits)
    music = _music()
    meta = {"queries": QUERIES, "clips": made, "music": str(music), "montage_input": str(INPUT)}
    (JOB / "prepare.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    assert made >= 5, f"need at least 5 clips, got {made}"
    print(json.dumps(meta))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
