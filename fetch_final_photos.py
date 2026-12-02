import urllib.request
import urllib.parse
import json
import ssl

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
HEADERS = {'User-Agent': 'Mozilla/5.0'}

def fetch(q, out):
    url = f"https://images-api.nasa.gov/search?q={urllib.parse.quote(q)}&media_type=image"
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, context=ctx, timeout=12) as r:
            data = json.loads(r.read().decode('utf-8'))
            for item in data.get('collection', {}).get('items', [])[:4]:
                for link in item.get('links', []):
                    href = link.get('href', '')
                    if href.endswith(('.jpg', '.jpeg', '.png')):
                        parts = urllib.parse.urlsplit(href)
                        safe_url = urllib.parse.urlunsplit((parts.scheme, parts.netloc, urllib.parse.quote(parts.path), parts.query, parts.fragment))
                        with urllib.request.urlopen(urllib.request.Request(safe_url, headers=HEADERS), context=ctx, timeout=12) as ir:
                            c = ir.read()
                            if len(c) > 20000:
                                with open(out, 'wb') as f:
                                    f.write(c)
                                print(f"✓ Sourced: {out} ({len(c):,} bytes)")
                                return
    except Exception as e:
        print(f"Error {q}: {e}")

fetch("Artemis moon base camp", "assets/nasa_moon_base/shot_02a_artemis_base_camp.jpg")
fetch("Lunar Gateway space station", "assets/nasa_moon_base/shot_02b_lunar_gateway_orbit.jpg")
fetch("supercomputer data center server", "assets/ai_moon_supercomputer/shot_09a_terrestrial_supercomputer.jpg")
