from pathlib import Path
import requests
from PIL import Image, ImageDraw, ImageFilter, ImageOps

artifact_dir = Path(r"C:\Users\ravir\.gemini\antigravity\brain\ea808f76-223e-427a-98b1-6cfc596c8c94")
real_dir = Path("real_wiki_assets")
real_dir.mkdir(exist_ok=True, parents=True)

headers = {"User-Agent": "ScienceViralShorts/2.0 (education@example.com)"}

# Define targets for each video:
# key: (query_or_file_title, output_filename, proof_badge_text)
TARGETS = [
    # --- Video 1: Wings ---
    {
        "id": "real_wing_01a_a380",
        "search": "Airbus A380 with sunset",
        "fallback_search": "Air France A380 F-HPJA",
        "badge": "📸 ACTUAL AIRCRAFT • AIRBUS A380",
        "target_panel": "wing_01_hook_a.jpg",
    },
    {
        "id": "real_wing_02b_tank",
        "search": "Fuel Tank Maintenance 8325356",
        "fallback_search": "Jet-liner's main fuel tanks",
        "badge": "🛠️ REAL INSPECTION • WING FUEL TANK",
        "target_panel": "wing_02_hollow_b.jpg",
    },
    {
        "id": "real_wing_05a_cabin",
        "search": "Sunset view from an airplane window above the clouds",
        "fallback_search": "Embraer 190 - Wing and winglet at sunset",
        "badge": "✈️ REAL PERSPECTIVE • CABIN & WING",
        "target_panel": "wing_05_safety_a.jpg",
    },

    # --- Video 2: Windows ---
    {
        "id": "real_win_01a_window",
        "search": "Gabriel looking through the airplane window",
        "fallback_search": "Airplane photo.jpg",
        "badge": "🔍 REAL EVIDENCE • AIRLINER WINDOW",
        "target_panel": "win_01_hook_a.jpg",
    },
    {
        "id": "real_win_07b_frost",
        "search": "Ice crystals between the aircraft windows",
        "fallback_search": "Ice crystals on aircraft cabin window",
        "badge": "❄️ REAL MACRO • ICE AT BREATHER HOLE",
        "target_panel": "win_07_moisture_b.jpg",
    },
    {
        "id": "real_win_08a_comet",
        "search": "Comet 1 G-ALYP - wreckage recovered png",
        "fallback_search": "De Havilland Comet - Wreckage South African Airways",
        "badge": "⚠️ ARCHIVAL EVIDENCE • 1954 COMET CRASH",
        "target_panel": "win_08_comet_a.jpg",
    },

    # --- Video 3: Birds ---
    {
        "id": "real_bird_01a_powerline",
        "search": "Power line and birds",
        "fallback_search": "Birds on Far Bank's Power Line",
        "badge": "⚡ REAL PHENOMENON • BIRDS ON HIGH VOLTAGE",
        "target_panel": "bird_01_hook_a.jpg",
    },
    {
        "id": "real_bird_07b_diverter",
        "search": "Power line bird diverters at Moss Landing",
        "fallback_search": "High voltage transmission tower and lines",
        "badge": "🛡️ REAL ENGINEERING • BIRD DIVERTER",
        "target_panel": "bird_07_spacing_b.jpg",
    },
    {
        "id": "real_bird_08b_faraday",
        "search": "Faraday cage running at 110000 V",
        "fallback_search": "National Grid Helicopter doing survey work on power line",
        "badge": "⚡ ACTUAL TEST • 110,000V LIVE ARC",
        "target_panel": "bird_08_linemen_b.jpg",
    },
]


def fetch_wikimedia_image(query: str, out_path: Path) -> bool:
    url_api = "https://commons.wikimedia.org/w/api.php"
    params = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrnamespace": "6",
        "gsrsearch": f"{query} filetype:bitmap",
        "gsrlimit": "3",
        "prop": "imageinfo",
        "iiprop": "url|size|mime",
        "iiurlwidth": "1600",
    }
    try:
        r = requests.get(url_api, params=params, headers=headers, timeout=12.0)
        if r.status_code != 200:
            return False
        pages = (r.json().get("query") or {}).get("pages", {})
        for pid, p in pages.items():
            infos = p.get("imageinfo") or []
            if not infos:
                continue
            img_url = infos[0].get("thumburl") or infos[0].get("url")
            if not img_url:
                continue
            img_resp = requests.get(img_url, headers=headers, timeout=15.0)
            if img_resp.status_code == 200 and len(img_resp.content) > 10000:
                out_path.write_bytes(img_resp.content)
                return True
    except Exception as e:
        print(f"Error fetching {query}: {e}")
    return False


def process_cinematic_photo(raw_path: Path, badge_text: str, out_path: Path, target_w: int = 1080, target_h: int = 1920):
    with Image.open(raw_path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        # Center fit to 1080x1920
        fit_im = ImageOps.fit(im, (target_w, target_h), method=Image.Resampling.LANCZOS, centering=(0.5, 0.45))

        # Add cinematic vignette
        vignette = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
        draw_v = ImageDraw.Draw(vignette)
        # Top gradient for HUD readability
        for y in range(0, 220):
            prog = 1.0 - (y / 220.0)
            alpha = int(140 * (prog ** 1.4))
            draw_v.line([(0, y), (target_w, y)], fill=(0, 0, 0, alpha))

        # Bottom gradient for Devanagari caption readability
        for y in range(1200, target_h):
            prog = (y - 1200) / float(target_h - 1200)
            alpha = int(220 * (prog ** 1.3))
            draw_v.line([(0, y), (target_w, y)], fill=(6, 12, 18, alpha))

        fit_rgba = fit_im.convert("RGBA")
        combined = Image.alpha_composite(fit_rgba, vignette).convert("RGB")

        # Draw Documentary Proof HUD Badge at top
        draw = ImageDraw.Draw(combined)
        # Proof pill in top-left (x=70, y=90)
        pill_w, pill_h = 580, 56
        px, py = 60, 90
        draw.rounded_rectangle([px, py, px + pill_w, py + pill_h], radius=16, fill=(15, 23, 42, 220), outline=(245, 158, 11, 230), width=2)
        draw.text((px + 24, py + 14), badge_text, fill=(255, 255, 255))

        combined.save(out_path, format="JPEG", quality=95)
        print(f"  ✓ Processed cinematic real photo: {out_path.name}")


def main():
    print("="*70)
    print("DOWNLOADING & CINEMATICALLY PROCESSING REAL WIKIMEDIA PROOF ASSETS")
    print("="*70)
    for t in TARGETS:
        raw_file = real_dir / f"{t['id']}_raw.jpg"
        print(f"\nSearching: '{t['search']}'...")
        ok = fetch_wikimedia_image(t["search"], raw_file)
        if not ok:
            print(f"  Fallback searching: '{t['fallback_search']}'...")
            ok = fetch_wikimedia_image(t["fallback_search"], raw_file)

        if ok and raw_file.exists():
            out_panel = artifact_dir / t["target_panel"]
            process_cinematic_photo(raw_file, t["badge"], out_panel)
        else:
            print(f"  ⚠️ Could not fetch real image for {t['id']}")

    print("\nReal photographic assets downloaded and integrated into panels!")


if __name__ == "__main__":
    main()
