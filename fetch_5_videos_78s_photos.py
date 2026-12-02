"""
fetch_5_videos_78s_photos.py — Fetches 17+ unique Public Domain / CC0 photos
per video from Wikimedia Commons (NASA / USAF / LoC / PD), with polite delays
to avoid HTTP 429 rate-limiting, and logs licenses_manifest_78s.json.
"""
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

SEARCH_TERMS = {
    "apollo_12_lightning": [
        "Apollo 12", "Saturn V launch", "Alan Bean Apollo 12", "Pete Conrad",
        "Apollo Mission Control Houston", "Apollo Lunar Module",
    ],
    "bear_ww3_1962": [
        "Cuban Missile Crisis", "F-106 Delta Dart", "NORAD Cheyenne Mountain",
        "B-52 Stratofortress Cold War", "USAF radar station", "John F Kennedy 1962",
    ],
    "west_ford_needles": [
        "Project West Ford", "Atlas Agena", "Earth from space NASA",
        "Deep space antenna dish", "MIT Lincoln Laboratory", "Rocket launch 1963",
    ],
    "principia_1_plus_1": [
        "Bertrand Russell", "Alfred North Whitehead", "Principia Mathematica",
        "Trinity College Cambridge library", "Antique mathematics book", "ENIAC computer",
    ],
    "christmas_catalog_1975": [
        "Vintage Christmas tree 1960s", "Library of Congress Christmas toys",
        "Vintage toy train", "Antique doll shop", "Vintage department store Christmas",
        "Snowy winter street 1960s",
    ],
}


def fetch_pd_images(queries: list[str], out_dir: Path, target_count: int = 17) -> list[dict]:
    out_dir.mkdir(parents=True, exist_ok=True)
    existing = sorted([p for p in out_dir.glob("pd_*.jpg") if p.stat().st_size > 8000])
    manifest = [{"src": str(p), "license": "public_domain", "title": p.name} for p in existing]
    seen_urls = set()

    if len(manifest) >= target_count:
        return manifest[:target_count]

    idx = len(manifest) + 1
    for q in queries:
        if len(manifest) >= target_count:
            break
        url = (
            f"https://commons.wikimedia.org/w/api.php?action=query&generator=search"
            f"&gsrnamespace=6&gsrsearch={urllib.parse.quote(q)}&gsrlimit=12"
            f"&prop=imageinfo&iiprop=url|mime|extmetadata&format=json"
        )
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ShortVideoStudio-PD-Fetcher/1.0"})
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            pages = data.get("query", {}).get("pages", {})
            for p in pages.values():
                if len(manifest) >= target_count:
                    break
                info = (p.get("imageinfo") or [{}])[0]
                mime = info.get("mime", "")
                img_url = info.get("url", "")
                if mime not in ("image/jpeg", "image/png") or not img_url or img_url in seen_urls:
                    continue
                meta = info.get("extmetadata", {})
                lic = str((meta.get("LicenseShortName") or {}).get("value", "")).lower()
                if not ("public domain" in lic or "cc0" in lic or "pd-" in lic):
                    continue
                seen_urls.add(img_url)
                dest = out_dir / f"pd_{idx:02d}.jpg"
                try:
                    ireq = urllib.request.Request(img_url, headers={"User-Agent": "ShortVideoStudio-PD-Fetcher/1.0"})
                    with urllib.request.urlopen(ireq, timeout=15) as iresp:
                        raw = iresp.read()
                    if len(raw) > 10000:
                        dest.write_bytes(raw)
                        manifest.append({"src": str(dest), "license": "public_domain", "title": p.get("title", ""), "url": img_url})
                        print(f"    ✓ [{len(manifest)}/{target_count}] {dest.name} ({lic})")
                        idx += 1
                    time.sleep(0.6)
                except Exception:
                    time.sleep(0.8)
                    continue
        except Exception as exc:
            print(f"    ⚠️ Query '{q}' error: {exc}")
            time.sleep(1.5)
    return manifest


def main():
    base = Path("assets/batch_5_videos")
    all_manifests = {}
    for topic, queries in SEARCH_TERMS.items():
        print(f"\n📸 Fetching 17 unique Public Domain photos for: {topic}")
        pdir = base / topic / "pd_photos"
        m = fetch_pd_images(queries, pdir, target_count=17)
        all_manifests[topic] = m
        (base / topic / "pd_manifest.json").write_text(json.dumps(m, indent=2), encoding="utf-8")
        print(f"  => {topic}: {len(m)}/17 PD photos ready")


if __name__ == "__main__":
    main()
