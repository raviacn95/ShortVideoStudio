"""
download_ai_moon_assets.py
=============================================================================
Downloads authentic NASA & public archive assets for Topic 1:
'The First AI Supercomputer on the Moon' (Astrolab FLIP + HPE Spaceborne)
"""
import urllib.request
import urllib.parse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TARGET_DIR = ROOT / "assets" / "ai_moon_supercomputer"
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
        clean_url = urllib.parse.quote(col_url, safe=":/?&=")
        assets = fetch_json(clean_url)
        mp4s = [a for a in assets if a.endswith("~orig.mp4") or a.endswith("~medium.mp4") or a.endswith(".mp4")]
        if mp4s:
            # Prefer medium for fast download
            chosen = next((m for m in mp4s if "medium" in m), mp4s[0])
            out_path = TARGET_DIR / filename
            download_file(chosen, out_path)
    except Exception as e:
        print(f"  ⚠️ Error fetching video '{query}': {e}")

def run():
    print("🚀 Downloading Authentic Assets for 'The First AI Supercomputer on the Moon'...")

    # Real Images
    search_nasa_image("Spaceborne Computer 2", "shot_01a_hpe_spaceborne_computer_chassis.jpg")
    search_nasa_image("Lunar Reconnaissance Orbiter Moon South Pole", "shot_01b_lunar_south_pole_shackleton.jpg")
    search_nasa_image("Lunar Terrain Vehicle Testing", "shot_02a_astrolab_flip_rover_prototype.jpg")
    search_nasa_image("Intuitive Machines Nova-C lunar lander", "shot_03a_clps_lunar_lander_surface.jpg")
    search_nasa_image("Spaceborne Computer-2 testing", "shot_04a_hpe_ai_server_hardware.jpg")
    search_nasa_image("Laser Communications Relay Demonstration LCRD", "shot_05a_earth_moon_laser_comm.jpg")
    search_nasa_image("Moon South Pole illumination water ice", "shot_06a_permanently_shadowed_crater.jpg")
    search_nasa_image("Astronaut lunar surface geology science", "shot_07a_lunar_geologist_ai_assist.jpg")
    search_nasa_image("Artemis lunar rover navigation", "shot_08a_autonomous_navigation_rover.jpg")
    search_nasa_image("Moon base habitat future architecture", "shot_09a_future_ai_lunar_city.jpg")

    # Real Videos
    search_nasa_video("Artemis I Launch", "clip_01_rocket_liftoff_space.mp4")
    search_nasa_video("Moon Base Update Lunar Rovers", "clip_02_lunar_rover_surface_drive.mp4")

    print("✨ Asset download complete for Topic 1!")

if __name__ == "__main__":
    run()
