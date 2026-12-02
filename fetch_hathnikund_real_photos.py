"""
fetch_hathnikund_real_photos.py — Fetches verified Wikimedia Commons & Openverse CC0/PD/CC-BY
modern documentary photographs for the Hathnikund Barrage Case and creates a labeled contact sheet
so every photo can be visually verified before rendering.
"""
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

OUT_DIR = Path("assets/crime_hathnikund/pd_photos")
MANIFEST_PATH = Path("assets/crime_hathnikund/pd_manifest.json")
SHEET_PATH = Path("assets/crime_hathnikund/candidates_sheet.jpg")

# Seed already-verified clean modern photos on disk
CURATED_EXISTING = [
    {
        "file": "real_01.jpg",
        "title": "File:Hanthnikund Barrage.jpg",
        "license": "cc_by",
        "license_raw": "CC BY-SA 4.0",
        "artist": "Owais Khursheed (Wikimedia Commons)",
        "beat_tag": "barrage_location",
    },
    {
        "file": "real_05.jpg",
        "title": "File:Yamuna bridge on Yamuna river, naer Mussoorie, Uttarakhand 01.jpg",
        "license": "cc_by",
        "license_raw": "CC BY-SA 4.0",
        "artist": "Pinakpani (Wikimedia Commons)",
        "beat_tag": "yamuna_uttarakhand",
    },
    {
        "file": "real_04.jpg",
        "title": "File:Female scientist with DNA sample pippetting.jpg",
        "license": "public_domain",
        "license_raw": "Public domain",
        "artist": "Daniel Sone / NCI",
        "beat_tag": "dna_pipette",
    },
    {
        "file": "cc0_31.jpg",
        "title": "Security CCTV Camera",
        "license": "cc0",
        "license_raw": "CC0",
        "artist": "Cezary Borysiuk",
        "beat_tag": "cctv",
    },
    {
        "file": "cc0_32.jpg",
        "title": "Courtroom One Gavel",
        "license": "cc0",
        "license_raw": "CC0",
        "artist": "Joe Gratz",
        "beat_tag": "court_gavel",
    },
    {
        "file": "cc0_33.jpg",
        "title": "Police Patrol Car",
        "license": "cc0",
        "license_raw": "CC0",
        "artist": "Matt Popovich",
        "beat_tag": "police_car",
    },
    {
        "file": "cc0_36.jpg",
        "title": "Flowing River Dawn",
        "license": "cc0",
        "license_raw": "CC PDM",
        "artist": "Bonnie Moreland",
        "beat_tag": "river_water",
    },
    {
        "file": "cc0_43.jpg",
        "title": "Forensic Lab Cell Sample Analysis",
        "license": "cc0",
        "license_raw": "CC0",
        "artist": "Carol M. Highsmith / pingnews",
        "beat_tag": "lab_analysis",
    },
    {
        "file": "ov_15.jpg",
        "title": "Courtroom Gavel - Judge - Court Hearing",
        "license": "cc_by",
        "license_raw": "CC BY-SA",
        "artist": "weiss_paarz_photos",
        "beat_tag": "court_hearing",
    },
    {
        "file": "ov_16.jpg",
        "title": "Handcuffs (Arrest & Custody)",
        "license": "cc_by",
        "license_raw": "CC BY",
        "artist": "krossbow",
        "beat_tag": "arrest_custody",
    },
    {
        "file": "ov_17.jpg",
        "title": "Magnifying Glass (Investigation)",
        "license": "cc_by",
        "license_raw": "CC BY-SA",
        "artist": "Ivy Dawned",
        "beat_tag": "forensic_search",
    },
]

# Fetch modern CC0 / Public Domain photos from Openverse to ensure 14+ PD/CC0 photos
OPENVERSE_QUERIES = [
    ("canal water flowing river bank", "canal_water"),
    ("cell phone tower antenna sunset", "telecom_tower"),
    ("motorcycle dark road night", "motorcycle_road"),
    ("police crime scene tape", "crime_tape"),
    ("dna laboratory microscope tubes", "dna_tubes"),
    ("highway bridge river misty", "misty_bridge"),
    ("dark river water night reflection", "night_water"),
    ("scales of justice courtroom law", "justice_scales"),
    ("indian mountains valley road", "uttarakhand_hills"),
    ("evidence folder forensic file", "case_file"),
]

# Also try a few Wikimedia Commons modern queries (non-1800s!)
WIKI_QUERIES = [
    ("Shakti Canal Dehradun OR Dakpathar", "canal_uttarakhand"),
    ("Dehradun valley hills modern", "dehradun_modern"),
    ("Yamuna river barrage OR river Uttarakhand", "yamuna_barrage"),
]

BAD_PATTERNS = re.compile(
    r"(rawpixel|18\d\d|19[0-4]\d|etching|engraving|lithograph|illustration|cartoon|clipart|diagram|logo|watermark|portrait of)",
    re.IGNORECASE,
)


def fetch_json(url: str, timeout: int = 12):
    req = urllib.request.Request(url, headers={"User-Agent": "ShortVideoStudio-CrimeDoc/2.0 (research)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def download_valid_image(url: str, dest: Path) -> bool:
    if any(bad in url.lower() for bad in ("rawpixel", "wikimedia.org/wiki/file:", ".svg")):
        return False
    req = urllib.request.Request(url, headers={"User-Agent": "ShortVideoStudio-CrimeDoc/2.0 (research)"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        raw = resp.read()
    if len(raw) < 18000:
        return False
    dest.write_bytes(raw)
    try:
        with Image.open(dest) as im:
            w, h = im.size
            if w < 640 or h < 420:
                dest.unlink(missing_ok=True)
                return False
            im.convert("RGB").save(dest, format="JPEG", quality=92)
        return True
    except Exception:
        dest.unlink(missing_ok=True)
        return False


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = []
    seen_titles = set()
    seen_urls = set()

    for item in CURATED_EXISTING:
        p = OUT_DIR / item["file"]
        if p.exists():
            manifest.append({
                "src": str(p),
                "title": item["title"],
                "license": item["license"],
                "license_raw": item["license_raw"],
                "artist": item["artist"],
                "beat_tag": item["beat_tag"],
                "url": "",
            })
            seen_titles.add(item["title"][:35].lower())

    next_id = 50

    for query, tag in OPENVERSE_QUERIES:
        url = (
            f"https://api.openverse.org/v1/images/?q={urllib.parse.quote(query)}"
            f"&license=cc0,pdm&page_size=8"
        )
        try:
            data = fetch_json(url)
            added = 0
            for res in data.get("results", []):
                if added >= 1:
                    break
                title = (res.get("title") or "").strip()
                img_url = res.get("url") or ""
                if not img_url or img_url in seen_urls or BAD_PATTERNS.search(title) or BAD_PATTERNS.search(img_url):
                    continue
                if title[:35].lower() in seen_titles:
                    continue
                lic = (res.get("license") or "cc0").lower()
                dest = OUT_DIR / f"cc0_{next_id:02d}.jpg"
                if download_valid_image(img_url, dest):
                    seen_urls.add(img_url)
                    seen_titles.add(title[:35].lower())
                    manifest.append({
                        "src": str(dest),
                        "title": title or query,
                        "license": "public_domain" if "pdm" in lic else "cc0",
                        "license_raw": f"CC {lic.upper()}",
                        "artist": (res.get("creator") or "Openverse Contributor")[:80],
                        "beat_tag": tag,
                        "url": img_url,
                    })
                    print(f"  ✓ Openverse {dest.name} [{lic}] ({tag}): {title[:50]}")
                    next_id += 1
                    added += 1
            time.sleep(0.4)
        except Exception as exc:
            print(f"  ⚠️ Openverse '{query}' failed: {exc}")

    for query, tag in WIKI_QUERIES:
        url = (
            f"https://commons.wikimedia.org/w/api.php?action=query&generator=search"
            f"&gsrnamespace=6&gsrsearch={urllib.parse.quote(query)}&gsrlimit=6"
            f"&prop=imageinfo&iiprop=url|mime|extmetadata&format=json"
        )
        try:
            data = fetch_json(url)
            pages = data.get("query", {}).get("pages", {})
            added = 0
            for p in pages.values():
                if added >= 1:
                    break
                title = p.get("title", "")
                if title[:35].lower() in seen_titles or BAD_PATTERNS.search(title):
                    continue
                info = (p.get("imageinfo") or [{}])[0]
                if info.get("mime") not in ("image/jpeg", "image/png"):
                    continue
                img_url = info.get("url", "")
                if not img_url or img_url in seen_urls:
                    continue
                meta = info.get("extmetadata", {})
                lic_raw = str((meta.get("LicenseShortName") or {}).get("value", ""))
                lic_low = lic_raw.lower()
                is_pd = ("public domain" in lic_low or "cc0" in lic_low or "pd-" in lic_low)
                is_cc = ("cc by" in lic_low or "cc-by" in lic_low)
                if not (is_pd or is_cc):
                    continue
                artist_raw = re.sub(r"<[^>]+>", "", str((meta.get("Artist") or {}).get("value", "Wikimedia Commons")))
                dest = OUT_DIR / f"wiki_{next_id:02d}.jpg"
                if download_valid_image(img_url, dest):
                    seen_urls.add(img_url)
                    seen_titles.add(title[:35].lower())
                    manifest.append({
                        "src": str(dest),
                        "title": title,
                        "license": "public_domain" if is_pd else "cc_by",
                        "license_raw": lic_raw,
                        "artist": artist_raw.strip()[:80],
                        "beat_tag": tag,
                        "url": img_url,
                    })
                    print(f"  ✓ Wikimedia {dest.name} [{lic_raw}] ({tag}): {title[:50]}")
                    next_id += 1
                    added += 1
            time.sleep(0.8)
        except Exception as exc:
            print(f"  ⚠️ Wikimedia '{query}' failed: {exc}")

    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"\n📸 Saved {len(manifest)} candidate photos to {MANIFEST_PATH}")

    # Build a crisp contact sheet for manual visual QA
    cols = 4
    rows = max(1, (len(manifest) + cols - 1) // cols)
    tw, th = 360, 270
    sheet = Image.new("RGB", (cols * tw, rows * th), (15, 20, 28))
    d = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for i, item in enumerate(manifest):
        x = (i % cols) * tw
        y = (i // cols) * th
        try:
            with Image.open(item["src"]) as im:
                fit = ImageOps.fit(im.convert("RGB"), (tw - 8, th - 40))
            sheet.paste(fit, (x + 4, y + 4))
        except Exception:
            pass
        lbl = f"{Path(item['src']).name} [{item['license']}] {item.get('beat_tag','')}"
        d.text((x + 8, y + th - 32), lbl[:44], fill=(240, 248, 255), font=font)
    sheet.save(SHEET_PATH, format="JPEG", quality=92)
    print(f"🖼️ Contact sheet written to {SHEET_PATH}")


if __name__ == "__main__":
    main()
