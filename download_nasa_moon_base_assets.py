"""
download_nasa_moon_base_assets.py
=============================================================================
Downloads authentic NASA & public archive assets for Topic 2:
'NASA's Moon Base Plan' (Artemis Base Camp, LTV, Fission Surface Power, Starship HLS)
"""
import urllib.request
import urllib.parse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TARGET_DIR = ROOT / "assets" / "nasa_moon_base"
TARGET_DIR.mkdir(parents=True, exist_ok=True)

USER_AGENT = "ShortVideoStudio/1.0 (contact@shortvideostudio.org)"

def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))

def download_file(url, out_path):
    if out_path.exists() and out_path.stat().st_size > 50000:
        print(f"  ✓ Cached: {out_path.name}")
        return
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp, open(out_path, "wb") as f:
        f.write(resp.read())
    print(f"  ✓ Downloaded: {out_path.name} ({out_path.stat().st_size:,} bytes)")

def search_nasa_image(query, filename):
    safe_q = urllib.parse.quote(query)
    url = f"https://images-api.nasa.gov/search?q={safe_q}&media_type=image"
    try:
        data = fetch_json(url)
        items = data.get("collection", {}).get("items", [])
        if not items:
            print(f"  ⚠️ No NASA results for '{query}'")
            return
        img_url = items[0]["links"][0]["href"]
        out_path = TARGET_DIR / filename
        download_file(img_url, out_path)
    except Exception as e:
        print(f"  ⚠️ Error fetching '{query}': {e}")

def search_nasa_video(query, filename):
    safe_q = urllib.parse.quote(query)
    url = f"https://images-api.nasa.gov/search?q={safe_q}&media_type=video"
    try:
        data = fetch_json(url)
        items = data.get("collection", {}).get("items", [])
        if not items:
            print(f"  ⚠️ No NASA video results for '{query}'")
            return
        col_url = items[0]["href"]
        clean_col_url = urllib.parse.quote(col_url, safe=":/?&=")
        assets = fetch_json(clean_col_url)
        mp4s = [a for a in assets if a.endswith("~orig.mp4") or a.endswith("~medium.mp4") or a.endswith(".mp4")]
        if mp4s:
            chosen = next((m for m in mp4s if "medium" in m), mp4s[0])
            clean_chosen = urllib.parse.quote(chosen, safe=":/?&=")
            out_path = TARGET_DIR / filename
            download_file(clean_chosen, out_path)
    except Exception as e:
        print(f"  ⚠️ Error fetching video '{query}': {e}")

def run():
    print("🌙 Downloading Authentic Assets for 'NASA's Moon Base Plan'...")

    # Real Images
    search_nasa_image("Starship HLS on the Moon for NASA Artemis", "shot_01a_spacex_starship_hls_moon.jpg")
    search_nasa_image("Lunar Terrain Vehicle Testing jsc2024", "shot_01b_nasa_ltv_rover_rockyard.jpg")
    search_nasa_image("Artemis Base Camp surface concept", "shot_02a_artemis_base_camp_habitat.jpg")
    search_nasa_image("Fission Surface Power Moon nuclear", "shot_03a_fission_surface_power_reactor.jpg")
    search_nasa_image("Apollo 17 Lunar Roving Vehicle", "shot_04a_apollo_lrv_historical_contrast.jpg")
    search_nasa_image("VIPER lunar rover water ice drill", "shot_05a_viper_water_ice_drill.jpg")
    search_nasa_image("Blue Origin Blue Moon cargo lander", "shot_06a_blue_origin_blue_moon_lander.jpg")
    search_nasa_image("NASA 3D printed lunar habitat regolith", "shot_07a_3d_printed_regolith_bunker.jpg")
    search_nasa_image("JAXA pressurized lunar rover", "shot_08a_jaxa_pressurized_rover_toyota.jpg")
    search_nasa_image("Artemis astronauts lunar south pole exploration", "shot_09a_astronauts_south_pole_ridge.jpg")

    # Real Videos
    search_nasa_video("Moon Base Update Lunar Rovers", "clip_01_nasa_moon_base_rovers.mp4")
    search_nasa_video("Artemis Space Launch System Liftoff", "clip_02_sls_artemis_liftoff.mp4")

    print("✨ Asset download complete for Topic 2!")

if __name__ == "__main__":
    run()
