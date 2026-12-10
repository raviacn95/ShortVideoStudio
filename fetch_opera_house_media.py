"""fetch_opera_house_media.py — Fetch verified Wikimedia Commons photos & videos for the 1987 Mumbai Opera House Fake CBI Heist."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Dict, List, Tuple

import requests

OUT_DIR = Path("assets/crime_opera_house_1987")
PHOTO_DIR = OUT_DIR / "press_photos"
CLIP_DIR = OUT_DIR / "clips_raw"
UA = "ShortVideoStudio/1.0 (https://github.com/raviacn95/ShortVideoStudio; documentary-research)"

PHOTO_QUERIES: List[Tuple[str, str]] = [
    ("opera_01_royal_opera_house", "Royal Opera House Mumbai"),
    ("opera_02_taj_palace", "Taj Mahal Palace Mumbai"),
    ("opera_03_nariman_point", "Nariman Point Mumbai skyline"),
    ("opera_04_times_india", "Times of India building Mumbai"),
    ("opera_05_zaveri_bazaar", "Zaveri Bazaar Mumbai jewelry"),
    ("opera_06_padmini_taxi", "Premier Padmini taxi Mumbai"),
    ("opera_07_mumbai_police", "Crawford Market Mumbai"),
    ("opera_08_cbi_delhi", "Central Bureau of Investigation headquarters New Delhi"),
    ("opera_09_flora_fountain", "Flora Fountain Hutatma Chowk Mumbai"),
    ("opera_10_bombay_high_court", "Bombay High Court building"),
    ("opera_11_marine_drive", "Marine Drive Mumbai"),
    ("opera_12_gold_jewellery", "Gold jewellery India"),
    ("opera_13_rbi_mumbai", "Reserve Bank of India Mumbai"),
    ("opera_14_vile_parle", "Vile Parle Mumbai street station"),
]

VIDEO_QUERIES: List[Tuple[str, str]] = [
    ("clip_mumbai_traffic", "Mumbai street traffic filetype:video"),
    ("clip_mumbai_night", "Mumbai Marine Drive filetype:video"),
]


def _commons_search_files(query: str, limit: int = 12) -> List[dict]:
    url = "https://commons.wikimedia.org/w/api.php"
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
        lic_raw = str((ext.get("LicenseShortName") or {}).get("value", "CC BY-SA"))
        credit = re.sub(r"<[^>]+>", "", str((ext.get("Artist") or {}).get("value", "Wikimedia Commons"))).strip()[:80] or "Wikimedia Commons"
        lic_low = lic_raw.lower()
        if "public domain" in lic_low or "pd" in lic_low:
            norm_lic = "public_domain"
        elif "cc0" in lic_low:
            norm_lic = "cc0"
        elif "cc" in lic_low:
            norm_lic = "cc_by"
        else:
            continue
        results.append({
            "title": p.get("title", ""),
            "url": info.get("url", ""),
            "mime": (info.get("mime") or "").lower(),
            "width": int(info.get("width") or 0),
            "height": int(info.get("height") or 0),
            "size": int(info.get("size") or 0),
            "license": norm_lic,
            "license_label": lic_raw,
            "attribution": f"Wikimedia Commons ({credit}, {lic_raw})",
        })
    return results


def _download(url: str, dest: Path) -> bool:
    if dest.exists() and dest.stat().st_size > 20_000:
        return True
    try:
        r = requests.get(url, headers={"User-Agent": UA}, timeout=60, stream=True)
        r.raise_for_status()
        with dest.open("wb") as f:
            for chunk in r.iter_content(chunk_size=131072):
                if chunk:
                    f.write(chunk)
        return dest.stat().st_size > 20_000
    except Exception as exc:
        print(f"  ! download fail {dest.name}: {exc}")
        dest.unlink(missing_ok=True)
        return False


def main() -> None:
    PHOTO_DIR.mkdir(parents=True, exist_ok=True)
    CLIP_DIR.mkdir(parents=True, exist_ok=True)
    manifest: List[Dict] = []
    seen_urls = set()

    print("=== Fetching Verified Wikimedia Commons Photos (Mumbai 1987 Heist) ===")
    for tag, q in PHOTO_QUERIES:
        try:
            cands = _commons_search_files(q, limit=12)
        except Exception as exc:
            print(f"  ! query fail {tag}: {exc}")
            continue
        cands.sort(key=lambda c: c["width"] * c["height"], reverse=True)
        picked = None
        for c in cands:
            if c["mime"] != "image/jpeg":
                continue
            if min(c["width"], c["height"]) < 700 or c["size"] > 18_000_000:
                continue
            if c["url"] in seen_urls:
                continue
            picked = c
            break
        if not picked:
            print(f"  - no JPEG >= 700px for {tag} ({q})")
            continue
        dest = PHOTO_DIR / f"{tag}.jpg"
        if _download(picked["url"], dest):
            seen_urls.add(picked["url"])
            manifest.append({
                "tag": tag,
                "src": str(dest.resolve()),
                "title": picked["title"],
                "url": picked["url"],
                "width": picked["width"],
                "height": picked["height"],
                "license": picked["license"],
                "attribution": picked["attribution"],
                "type": "photo",
            })
            print(f"  + {dest.name}: {picked['width']}x{picked['height']} [{picked['license']}] ({picked['title'][:48]})")
        time.sleep(0.2)

    print("\n=== Fetching Wikimedia Commons Videos ===")
    for tag, q in VIDEO_QUERIES:
        try:
            cands = _commons_search_files(q, limit=8)
        except Exception as exc:
            print(f"  ! video query fail {tag}: {exc}")
            continue
        cands.sort(key=lambda c: (c["width"] * c["height"], c["size"]), reverse=True)
        picked = None
        for c in cands:
            if not (c["mime"].startswith("video/") or c["url"].lower().endswith((".webm", ".mp4", ".ogv"))):
                continue
            if c["size"] > 35_000_000:
                continue
            if c["url"] in seen_urls:
                continue
            picked = c
            break
        if not picked:
            print(f"  - no video found for {tag}")
            continue
        ext = "." + picked["url"].split("?")[0].split(".")[-1].lower()
        dest = CLIP_DIR / f"{tag}{ext}"
        if _download(picked["url"], dest):
            seen_urls.add(picked["url"])
            manifest.append({
                "tag": tag,
                "src": str(dest.resolve()),
                "title": picked["title"],
                "url": picked["url"],
                "width": picked["width"],
                "height": picked["height"],
                "license": picked["license"],
                "attribution": picked["attribution"],
                "type": "video",
            })
            print(f"  + {dest.name}: {picked['width']}x{picked['height']} {picked['size']//1024}KB [{picked['license']}]")
        time.sleep(0.2)

    (OUT_DIR / "media_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    n_ph = sum(1 for m in manifest if m["type"] == "photo")
    n_vd = sum(1 for m in manifest if m["type"] == "video")
    print(f"\nDONE: {n_ph} verified photos + {n_vd} videos saved to {OUT_DIR}")


if __name__ == "__main__":
    main()
