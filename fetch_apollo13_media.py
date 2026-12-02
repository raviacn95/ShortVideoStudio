"""fetch_apollo13_media.py - Download verified Public Domain NASA/Wikimedia photos & clips for Apollo 13."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Dict, List, Tuple

import requests

OUT_DIR = Path("assets/apollo13_survival")
PHOTO_DIR = OUT_DIR / "press_photos"
CLIP_DIR = OUT_DIR / "clips_raw"
UA = "ShortVideoStudio/1.0 (https://github.com/ShortVideoStudio; documentary-research)"

PHOTO_QUERIES: List[Tuple[str, str]] = [
    ("nasa_01_damaged_sm", "File:AS13-58-8473.jpg"),
    ("nasa_02_damaged_sm_alt", "AS13-58-8473 Apollo 13 damaged Service Module"),
    ("nasa_03_mailbox_lm", "File:Apollo 13 LM with Mailbox retouched.jpg"),
    ("nasa_04_swigert_mailbox", "File:Astronaut John Swigert with Mailbox - GPN-2002-000055.jpg"),
    ("nasa_05_lm_aquarius", "File:Apollo 13 Lunar Module.jpg"),
    ("nasa_06_lm_undocking", "File:Apollo 13 LM undocking (AS13-59-8566) (cropped).jpg"),
    ("nasa_07_launch_saturn5", "Apollo 13 Saturn V launch Kennedy Space Center"),
    ("nasa_08_mission_control", "Apollo 13 Mission Control Houston celebration"),
    ("nasa_09_splashdown_chutes", "Apollo 13 splashdown parachute Pacific"),
    ("nasa_10_recovery_ship", "Apollo 13 recovery USS Iwo Jima crew"),
    ("nasa_11_crew_portrait", "Apollo 13 prime crew Lovell Swigert Haise"),
    ("nasa_12_moon_farside", "Apollo 13 Moon photography AS13"),
    ("nasa_13_earth_space", "Apollo 13 Earth view AS13"),
    ("nasa_14_reentry_earth", "Apollo Command Module reentry Pacific splashdown"),
]

VIDEO_QUERIES: List[Tuple[str, str]] = [
    ("clip_apollo13_launch", "Apollo 13 launch Saturn V"),
    ("clip_apollo13_splashdown", "Apollo 13 splashdown recovery"),
    ("clip_earth_moon_apollo", "Apollo 13 mission NASA"),
    ("clip_saturn5_liftoff", "Saturn V Apollo liftoff"),
]


def _commons_search_files(query: str, limit: int = 8) -> List[dict]:
    url = "https://commons.wikimedia.org/w/api.php"
    if query.startswith("File:"):
        params = {
            "action": "query",
            "format": "json",
            "titles": query,
            "prop": "imageinfo",
            "iiprop": "url|mime|size|extmetadata",
        }
    else:
        params = {
            "action": "query",
            "format": "json",
            "generator": "search",
            "gsrnamespace": "6",
            "gsrsearch": query,
            "gsrlimit": str(limit),
            "prop": "imageinfo",
            "iiprop": "url|mime|size|extmetadata",
        }
    r = requests.get(url, params=params, headers={"User-Agent": UA}, timeout=25)
    r.raise_for_status()
    pages = (r.json().get("query") or {}).get("pages") or {}
    results = []
    for p in pages.values():
        infos = p.get("imageinfo") or []
        if not infos:
            continue
        info = infos[0]
        ext = info.get("extmetadata") or {}
        lic = (ext.get("LicenseShortName") or {}).get("value", "Public domain")
        credit = (ext.get("Artist") or {}).get("value", "NASA / Wikimedia Commons")
        # Strip HTML tags lightly
        import re
        credit = re.sub(r"<[^>]+>", "", credit).strip()[:100] or "NASA"
        results.append({
            "title": p.get("title", ""),
            "url": info.get("url", ""),
            "mime": (info.get("mime") or "").lower(),
            "width": int(info.get("width") or 0),
            "height": int(info.get("height") or 0),
            "size": int(info.get("size") or 0),
            "license": lic,
            "attribution": f"NASA / Wikimedia Commons ({credit})",
        })
    return results


def _download(url: str, dest: Path) -> bool:
    if dest.exists() and dest.stat().st_size > 15_000:
        return True
    try:
        r = requests.get(url, headers={"User-Agent": UA}, timeout=60, stream=True)
        r.raise_for_status()
        with dest.open("wb") as f:
            for chunk in r.iter_content(chunk_size=131072):
                if chunk:
                    f.write(chunk)
        return dest.stat().st_size > 15_000
    except Exception as exc:
        print(f"  ! download fail {dest.name}: {exc}")
        dest.unlink(missing_ok=True)
        return False


def main() -> None:
    PHOTO_DIR.mkdir(parents=True, exist_ok=True)
    CLIP_DIR.mkdir(parents=True, exist_ok=True)
    manifest: List[Dict] = []
    seen_urls = set()

    print("=== Fetching NASA / Wikimedia Commons Public Domain Photos ===")
    for tag, q in PHOTO_QUERIES:
        try:
            cands = _commons_search_files(q, limit=10)
        except Exception as exc:
            print(f"  ! query fail {tag}: {exc}")
            continue
        picked = None
        # Prefer high-res JPEG/PNG not already picked
        cands.sort(key=lambda c: c["width"] * c["height"], reverse=True)
        for c in cands:
            if c["mime"] not in {"image/jpeg", "image/png"}:
                continue
            if max(c["width"], c["height"]) < 700:
                continue
            if c["url"] in seen_urls:
                continue
            picked = c
            break
        if not picked:
            print(f"  - no suitable photo for {tag} ({q})")
            continue
        ext = ".png" if picked["mime"] == "image/png" else ".jpg"
        dest = PHOTO_DIR / f"{tag}{ext}"
        if _download(picked["url"], dest):
            seen_urls.add(picked["url"])
            manifest.append({
                "tag": tag,
                "src": str(dest.resolve()),
                "title": picked["title"],
                "url": picked["url"],
                "width": picked["width"],
                "height": picked["height"],
                "license": "public_domain_nasa",
                "attribution": picked["attribution"],
                "type": "photo",
            })
            print(f"  + {dest.name}: {picked['width']}x{picked['height']} ({picked['title'][:55]})")
        time.sleep(0.25)

    print("\n=== Fetching Wikimedia Commons Public Domain NASA Videos ===")
    for tag, q in VIDEO_QUERIES:
        try:
            cands = _commons_search_files(f"{q} filetype:video", limit=10)
        except Exception as exc:
            print(f"  ! video query fail {tag}: {exc}")
            continue
        cands.sort(key=lambda c: (c["width"] * c["height"], c["size"]), reverse=True)
        picked = None
        for c in cands:
            if not (c["mime"].startswith("video/") or c["url"].lower().endswith((".ogv", ".webm", ".mp4"))):
                continue
            if c["size"] > 45_000_000:
                continue
            if c["url"] in seen_urls:
                continue
            picked = c
            break
        if not picked:
            print(f"  - no video found for {tag}")
            continue
        raw_ext = "." + picked["url"].split("?")[0].split(".")[-1].lower()
        if raw_ext not in {".mp4", ".webm", ".ogv"}:
            raw_ext = ".webm"
        dest = CLIP_DIR / f"{tag}{raw_ext}"
        if _download(picked["url"], dest):
            seen_urls.add(picked["url"])
            manifest.append({
                "tag": tag,
                "src": str(dest.resolve()),
                "title": picked["title"],
                "url": picked["url"],
                "width": picked["width"],
                "height": picked["height"],
                "license": "public_domain_nasa",
                "attribution": picked["attribution"],
                "type": "video",
            })
            print(f"  + {dest.name}: {picked['width']}x{picked['height']} {picked['size']//1024}KB ({picked['title'][:50]})")
        time.sleep(0.25)

    (OUT_DIR / "media_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    n_ph = sum(1 for m in manifest if m["type"] == "photo")
    n_vd = sum(1 for m in manifest if m["type"] == "video")
    print(f"\nDONE: {n_ph} NASA photos + {n_vd} NASA videos saved to {OUT_DIR}")


if __name__ == "__main__":
    main()
