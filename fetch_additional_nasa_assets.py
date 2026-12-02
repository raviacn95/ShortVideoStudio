import urllib.request
import urllib.parse
import json
import os
import ssl

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}

def fetch_nasa_image(query, target_path):
    encoded_q = urllib.parse.quote(query)
    api_url = f"https://images-api.nasa.gov/search?q={encoded_q}&media_type=image"
    try:
        req = urllib.request.Request(api_url, headers=HEADERS)
        with urllib.request.urlopen(req, context=ctx, timeout=15) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            items = data.get('collection', {}).get('items', [])
            for item in items[:5]:
                for link in item.get('links', []):
                    href = link.get('href', '')
                    if href.endswith(('.jpg', '.jpeg', '.png')):
                        # encode spaces and control characters in URL
                        parts = urllib.parse.urlsplit(href)
                        safe_path = urllib.parse.quote(parts.path)
                        safe_url = urllib.parse.urlunsplit((parts.scheme, parts.netloc, safe_path, parts.query, parts.fragment))
                        img_req = urllib.request.Request(safe_url, headers=HEADERS)
                        with urllib.request.urlopen(img_req, context=ctx, timeout=15) as img_resp:
                            content = img_resp.read()
                            if len(content) > 10000:
                                with open(target_path, 'wb') as f:
                                    f.write(content)
                                print(f"✓ Sourced: {target_path} ({len(content):,} bytes) from {query}")
                                return True
    except Exception as e:
        print(f"Error {query}: {e}")
    return False

# Sourcing missing assets
os.makedirs("assets/nasa_moon_base", exist_ok=True)
os.makedirs("assets/ai_moon_supercomputer", exist_ok=True)

targets_nasa = [
    ("Artemis III Starship lunar lander", "assets/nasa_moon_base/shot_01a_starship_hls_moon_surface.jpg"),
    ("Lunar terrain vehicle LTV rover", "assets/nasa_moon_base/shot_02a_ltv_rover_astronauts.jpg"),
    ("Moon base concept Artemis habitat", "assets/nasa_moon_base/shot_02b_artemis_base_camp_concept.jpg"),
    ("Blue Origin lunar lander Moon", "assets/nasa_moon_base/shot_06a_blue_moon_cargo_lander.jpg"),
    ("Shackleton crater lunar south pole", "assets/nasa_moon_base/shot_01b_shackleton_crater_rim.jpg"),
]

for q, p in targets_nasa:
    if not os.path.exists(p) or os.path.getsize(p) < 1000:
        fetch_nasa_image(q, p)

# For video: let's copy/link clip_02_lunar_rover_surface_drive.mp4 to nasa_moon_base if needed or check if clip_01 is downloading
