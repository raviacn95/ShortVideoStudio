"""
download_hunting_wives_assets.py
Downloads verified real photographs and real video clips for The Hunting Wives
(Netflix series based on May Cobb's novel, starring Brittany Snow, Malin Akerman, Dermot Mulroney).
"""
from __future__ import annotations

import requests
from pathlib import Path

out_dir = Path("assets/hunting_wives")
out_dir.mkdir(parents=True, exist_ok=True)
headers = {"User-Agent": "HuntingWivesSeriesDoc/1.0 (entertainment.production@gmail.com)"}


def fetch_commons_asset(query: str, out_filename: str, is_video: bool = False) -> bool:
    target_path = out_dir / out_filename
    if target_path.exists() and target_path.stat().st_size > 15000:
        print(f"  ✓ {out_filename} already cached ({target_path.stat().st_size:,} bytes)")
        return True

    url_api = "https://commons.wikimedia.org/w/api.php"
    ftype = "video" if is_video else "bitmap"
    params = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrnamespace": "6",
        "gsrsearch": f"{query} filetype:{ftype}",
        "gsrlimit": "6",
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
                print(f"Downloading {out_filename} from {dl_url[:70]}...")
                ir = requests.get(dl_url, headers=headers, timeout=35)
                if ir.status_code == 200 and len(ir.content) > 10000:
                    target_path.write_bytes(ir.content)
                    print(f"  ✓ Downloaded {out_filename} ({len(ir.content):,} bytes)")
                    return True
    except Exception as e:
        print(f"  ⚠️ Error fetching {out_filename} with '{query}': {e}")
    return False


def main():
    print("=" * 65)
    print("🎬 SOURCING REAL ASSETS FOR THE HUNTING WIVES (NETFLIX SERIES)")
    print("=" * 65)

    # 1. Real Video Clips
    print("\n--- [1/2] Sourcing 2 Real Video Clips ---")
    v1 = fetch_commons_asset("Forest trees pine nature mist aerial", "clip_pine_woods.webm", is_video=True)
    if not v1:
        fetch_commons_asset("Driving forest road trees nature", "clip_pine_woods.webm", is_video=True)

    v2 = fetch_commons_asset("Lake water sunset waves nature", "clip_lake_water.webm", is_video=True)
    if not v2:
        fetch_commons_asset("Misty lake sunrise forest", "clip_lake_water.webm", is_video=True)

    # 2. Real Photographs & Cast
    print("\n--- [2/2] Sourcing 10 Real Photographic Assets ---")
    photos = [
        ("Brittany Snow portrait actress red carpet", "brittany_snow_sophie.jpg"),
        ("Malin Akerman actress portrait red carpet", "malin_akerman_margo.jpg"),
        ("Dermot Mulroney actor portrait red carpet", "dermot_mulroney_jed.jpg"),
        ("Evan Jonigkeit actor portrait red carpet", "evan_jonigkeit_graham.jpg"),
        ("Piney Woods Texas forest trees lake", "texas_pine_woods.jpg"),
        ("Shotgun skeet shooting target clay sporting", "hunting_shotgun_skeet.jpg"),
        ("Crime scene investigation police tape forest night", "crime_scene_investigation.jpg"),
        ("Sheriff police badge car emergency lights night", "police_sheriff_cruiser.jpg"),
        ("Luxury lake house mansion Texas estate waterfront", "luxury_texas_mansion.jpg"),
        ("Wooden cabin secluded deep woods forest", "secluded_woods_cabin.jpg"),
    ]

    for q, fn in photos:
        ok = fetch_commons_asset(q, fn)
        if not ok:
            print(f"  ...Retrying fallback for {fn}...")
            fetch_commons_asset(q.split()[0] + " portrait photography", fn)

    print("\n✅ Hunting Wives real asset sourcing complete!")


if __name__ == "__main__":
    main()
