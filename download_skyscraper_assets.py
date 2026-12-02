"""
download_skyscraper_assets.py
Downloads 10 real photographic assets and 2 real video clips from Wikimedia Commons.
"""
from __future__ import annotations

import os
import requests
from pathlib import Path

out_dir = Path("assets/skyscraper_sway")
out_dir.mkdir(parents=True, exist_ok=True)
headers = {"User-Agent": "SkyscraperDoc/1.0 (educational@example.com)"}

def fetch_file(query: str, out_name: str, is_video: bool = False) -> bool:
    url_api = "https://commons.wikimedia.org/w/api.php"
    ftype = "video" if is_video else "bitmap"
    params = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrnamespace": "6",
        "gsrsearch": f"{query} filetype:{ftype}",
        "gsrlimit": "4",
        "prop": "imageinfo",
        "iiprop": "url|size|mime",
        "iiurlwidth": "1920",
    }
    try:
        r = requests.get(url_api, params=params, headers=headers, timeout=20)
        pages = r.json().get("query", {}).get("pages", {})
        for _, page in pages.items():
            info = page.get("imageinfo", [{}])[0]
            dl_url = info.get("url") if is_video else (info.get("thumburl") or info.get("url"))
            if dl_url:
                print(f"Downloading {out_name} from {dl_url[:65]}...")
                ir = requests.get(dl_url, headers=headers, timeout=35)
                if ir.status_code == 200 and len(ir.content) > 10000:
                    (out_dir / out_name).write_bytes(ir.content)
                    print(f"  ✓ Downloaded {out_name} ({len(ir.content):,} bytes)")
                    return True
    except Exception as e:
        print(f"Error fetching {out_name}: {e}")
    return False

# 1. Two Real Video Clips
print("\n--- [1/2] Sourcing 2 Real Video Clips ---")
v1 = fetch_file("Bangkok Skyscraper swimming pool during Myanmar earthquake", "clip_earthquake_sway.webm", is_video=True)
if not v1:
    fetch_file("Timelapse of high-rise buildings in Tokyo", "clip_earthquake_sway.webm", is_video=True)

v2 = fetch_file("Aerial views at sunrise of Chicago Illinois USA", "clip_chicago_aerial.webm", is_video=True)
if not v2:
    fetch_file("Doha Waterfront and Skyscraper Panorama", "clip_chicago_aerial.webm", is_video=True)

# 2. Ten Real Photos
print("\n--- [2/2] Sourcing 10 Real Photographic Assets ---")
photos = [
    ("Taipei 101 tower exterior Taiwan", "taipei_101_tower.jpg"),
    ("Taipei 101 tuned mass damper ball sphere", "taipei_101_damper_sphere.jpg"),
    ("Shanghai Tower spiral twist facade", "shanghai_tower_twist.jpg"),
    ("Burj Khalifa Dubai setbacks exterior", "burj_khalifa_setbacks.jpg"),
    ("Skyscraper steel frame construction beam", "skyscraper_steel_frame.jpg"),
    ("Willis Tower Sears Tower Chicago aerial clouds", "willis_tower_wind.jpg"),
    ("Tuned mass damper hydraulic piston shock absorber", "hydraulic_damper_piston.jpg"),
    ("Empire State Building lightning storm clouds", "empire_state_lightning.jpg"),
    ("Tokyo Skytree structural engineering earthquake", "tokyo_skytree_engineering.jpg"),
    ("Bamboo stalk bending wind flex", "bamboo_flexibility_biomimicry.jpg"),
]

for q, fn in photos:
    ok = fetch_file(q, fn)
    if not ok:
        print(f"Fallback search for {fn}...")
        fetch_file(q.split()[0] + " skyscraper architecture", fn)

print("\nFinished asset sourcing pass!")
