"""Fetch Wikimedia stills for the 1992 Bombay securities-scam documentary. No method, places only."""
from __future__ import annotations

import json
import time
from pathlib import Path

from fetch_opera_house_media import _commons_search_files, _download

OUT = Path("assets/crime_harshad_1992")
PHOTO = OUT / "press_photos"
QUERIES = [
    ("press_01.jpg", "Bombay Stock Exchange building Mumbai"),
    ("press_02.jpg", "Dalal Street Mumbai"),
    ("press_03.jpg", "Reserve Bank of India Mumbai"),
    ("press_04.jpg", "Times of India building Mumbai"),
    ("press_05.jpg", "State Bank of India Mumbai head office"),
    ("press_06.jpg", "Bombay High Court building"),
    ("press_07.jpg", "Rajabai Clock Tower Mumbai"),
    ("press_08.jpg", "Marine Drive Mumbai"),
    ("press_09.jpg", "Horniman Circle Mumbai"),
    ("press_10.jpg", "Nariman Point Mumbai skyline"),
    ("press_11.jpg", "Gateway of India Mumbai"),
    ("press_12.jpg", "Central Bureau of Investigation headquarters New Delhi"),
    ("press_13.jpg", "Crawford Market Mumbai"),
    ("press_14.jpg", "Flora Fountain Hutatma Chowk Mumbai"),
]


def main() -> None:
    PHOTO.mkdir(parents=True, exist_ok=True)
    manifest = []
    seen = set()
    for name, query in QUERIES:
        try:
            cands = _commons_search_files(query, limit=12)
        except Exception as exc:
            print(f"  ! {name}: {exc}")
            continue
        cands.sort(key=lambda c: c["width"] * c["height"], reverse=True)
        picked = None
        for c in cands:
            if c["mime"] != "image/jpeg" or c["url"] in seen:
                continue
            if min(c["width"], c["height"]) < 700 or c["size"] > 18_000_000:
                continue
            picked = c
            break
        if not picked:
            print(f"  - no JPEG for {name}")
            continue
        dest = PHOTO / name
        if _download(picked["url"], dest):
            seen.add(picked["url"])
            manifest.append({
                "src": str(dest.resolve()),
                "url": picked["url"],
                "title": picked["title"],
                "license": picked["license"],
                "attribution": picked["attribution"],
                "w": picked["width"],
                "h": picked["height"],
            })
            print(f"  + {name}: {picked['width']}x{picked['height']} {picked['title'][:56]}")
        time.sleep(0.15)
    (OUT / "press_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"DONE {len(manifest)} photos")


if __name__ == "__main__":
    main()
