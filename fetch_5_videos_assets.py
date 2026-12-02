"""
fetch_5_videos_assets.py — Fetches verified Wikimedia/NASA archival photos
for the 5 new viral documentary videos.
"""
import json
import urllib.parse
import urllib.request
from pathlib import Path

TOPICS = {
    "apollo_12_lightning": [
        ("apollo12_launch.jpg", "Apollo 12 launch Saturn V"),
        ("apollo12_surface.jpg", "Apollo 12 Pete Conrad lunar surface"),
        ("apollo12_command.jpg", "Apollo command module control panel switches"),
    ],
    "bear_ww3_1962": [
        ("f106_jet.jpg", "Convair F-106 Delta Dart"),
        ("cuban_missile_crisis.jpg", "Cuban Missile Crisis reconnaissance"),
        ("norad_bunker.jpg", "NORAD Cheyenne Mountain control"),
    ],
    "west_ford_needles": [
        ("west_ford_needles.jpg", "Project West Ford needles"),
        ("earth_orbit_space.jpg", "Earth from space horizon NASA"),
        ("atlas_agena_launch.jpg", "Atlas Agena rocket launch"),
    ],
    "principia_1_plus_1": [
        ("bertrand_russell.jpg", "Bertrand Russell portrait"),
        ("principia_mathematica.jpg", "Principia Mathematica"),
        ("old_library_books.jpg", "Stack of vintage books library"),
    ],
    "christmas_catalog_1975": [
        ("vintage_christmas_tree.jpg", "Vintage 1970s Christmas tree presents"),
        ("vintage_toys.jpg", "Vintage retro toys 1970s"),
        ("open_book_catalog.jpg", "Open vintage catalog magazine pages"),
    ],
}


def search_wikimedia_image(query: str) -> str | None:
    q = urllib.parse.quote(query)
    url = (
        f"https://commons.wikimedia.org/w/api.php?action=query&generator=search"
        f"&gsrnamespace=6&gsrsearch={q}&gsrlimit=5&prop=imageinfo&iiprop=url|mime&format=json"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "ShortVideoStudio/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        pages = data.get("query", {}).get("pages", {})
        for p in pages.values():
            info = (p.get("imageinfo") or [{}])[0]
            mime = info.get("mime", "")
            img_url = info.get("url", "")
            if mime in ("image/jpeg", "image/png") and img_url:
                return img_url
    except Exception as exc:
        print(f"  ⚠️ Search error for '{query}': {exc}")
    return None


def download_file(url: str, dest: Path) -> bool:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ShortVideoStudio/1.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = resp.read()
        if len(data) > 5000:
            dest.write_bytes(data)
            return True
    except Exception as exc:
        print(f"  ⚠️ Download error for {dest.name}: {exc}")
    return False


def main():
    base = Path("assets/batch_5_videos")
    for topic, queries in TOPICS.items():
        tdir = base / topic / "photos"
        tdir.mkdir(parents=True, exist_ok=True)
        print(f"\n📸 Fetching photos for: {topic}")
        for fname, query in queries:
            dest = tdir / fname
            if dest.exists() and dest.stat().st_size > 5000:
                print(f"  ✓ Cached: {fname}")
                continue
            url = search_wikimedia_image(query)
            if url and download_file(url, dest):
                print(f"  ✓ Downloaded: {fname} ({dest.stat().st_size:,} bytes)")
            else:
                print(f"  ⚠️ Could not fetch {fname} (will use procedural visual)")


if __name__ == "__main__":
    main()
