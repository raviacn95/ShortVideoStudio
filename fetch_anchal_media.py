"""fetch_anchal_media.py — Fetches Wikimedia Commons & Openverse PD/CC0 real images for Anchal Cold Case."""
import json
import urllib.parse
import urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps

OUT = Path("assets/crime_anchal/pd_photos")
MANIFEST = Path("assets/crime_anchal/pd_manifest.json")
SHEET = Path("assets/crime_anchal/pd_sheet.jpg")

WIKI_Q = [
    ("Kollam Kerala", "kollam_kerala"),
    ("Puducherry Promenade beach road", "puducherry"),
    ("Central Bureau of Investigation headquarters Delhi", "cbi_hq"),
    ("Kerala Police", "kerala_police"),
    ("Pathankot", "pathankot"),
    ("High Court of Kerala Ernakulam", "ernakulam_court"),
]

OV_Q = [
    ("vintage family photo album dark", "old_photo"),
    ("facial recognition technology monitor", "ai_screen"),
    ("handcuffs police desk dark", "arrest_cuffs"),
    ("dna laboratory samples test tubes", "dna_test"),
    ("courtroom judge gavel law", "court_gavel"),
    ("kerala village road palm trees", "kerala_road"),
]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = []
    seen = set()
    idx = 1

    for q, tag in WIKI_Q:
        url = (
            f"https://commons.wikimedia.org/w/api.php?action=query&generator=search"
            f"&gsrnamespace=6&gsrsearch={urllib.parse.quote(q)}&gsrlimit=6"
            f"&prop=imageinfo&iiprop=url|mime|extmetadata&format=json"
        )
        try:
            data = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "ShortVideoStudio/2.0"}), timeout=10).read().decode("utf-8"))
            for p in data.get("query", {}).get("pages", {}).values():
                info = (p.get("imageinfo") or [{}])[0]
                iu = info.get("url", "")
                tl = p.get("title", "")
                if not iu or iu in seen or info.get("mime") not in ("image/jpeg", "image/png"):
                    continue
                if any(b in tl.lower() for b in ("logo", "seal", "map", ".svg", "portrait", "18", "190")):
                    continue
                meta = info.get("extmetadata", {})
                lr = str((meta.get("LicenseShortName") or {}).get("value", ""))
                ll = lr.lower()
                is_pd = ("public domain" in ll or "cc0" in ll)
                is_cc = ("cc by" in ll or "cc-by" in ll)
                if not (is_pd or is_cc):
                    continue
                dest = OUT / f"wiki_{idx:02d}.jpg"
                raw = urllib.request.urlopen(urllib.request.Request(iu, headers={"User-Agent": "ShortVideoStudio/2.0"}), timeout=12).read()
                if len(raw) < 20000:
                    continue
                dest.write_bytes(raw)
                with Image.open(dest) as im:
                    if im.size[0] < 600:
                        dest.unlink()
                        continue
                    im.convert("RGB").save(dest, format="JPEG", quality=92)
                seen.add(iu)
                lic = "public_domain" if is_pd else "cc_by"
                manifest.append({
                    "src": str(dest),
                    "title": tl,
                    "license": lic,
                    "license_raw": lr,
                    "artist": "Wikimedia Commons",
                    "attribution": f"Wikimedia Commons ({lr})" if lic == "cc_by" else "",
                    "beat_tag": tag,
                    "url": iu,
                })
                print(f"WIKI: {dest.name} [{lr}] {tag}: {tl[:45]}")
                idx += 1
                break
        except Exception:
            pass

    for q, tag in OV_Q:
        url = f"https://api.openverse.org/v1/images/?q={urllib.parse.quote(q)}&license=cc0,pdm&page_size=6"
        try:
            data = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "ShortVideoStudio/2.0"}), timeout=10).read().decode("utf-8"))
            for it in data.get("results", []):
                iu = it.get("url", "")
                tl = it.get("title", "")
                if not iu or iu in seen or "rawpixel" in iu.lower():
                    continue
                if any(b in tl.lower() for b in ("portrait", "woman", "man", "face", "selfie")):
                    continue
                dest = OUT / f"ov_{idx:02d}.jpg"
                raw = urllib.request.urlopen(urllib.request.Request(iu, headers={"User-Agent": "ShortVideoStudio/2.0"}), timeout=12).read()
                if len(raw) < 20000:
                    continue
                dest.write_bytes(raw)
                with Image.open(dest) as im:
                    if im.size[0] < 600:
                        dest.unlink()
                        continue
                    im.convert("RGB").save(dest, format="JPEG", quality=92)
                seen.add(iu)
                lic = "public_domain" if "pdm" in (it.get("license") or "").lower() else "cc0"
                manifest.append({
                    "src": str(dest),
                    "title": tl or q,
                    "license": lic,
                    "license_raw": lic.upper(),
                    "artist": it.get("creator") or "Openverse",
                    "attribution": "",
                    "beat_tag": tag,
                    "url": iu,
                })
                print(f"OV:   {dest.name} [{lic}] {tag}: {tl[:45]}")
                idx += 1
                break
        except Exception:
            pass

    MANIFEST.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    if manifest:
        cols = 4
        rows = max(1, (len(manifest) + cols - 1) // cols)
        tw, th = 360, 270
        sheet = Image.new("RGB", (cols * tw, rows * th), (15, 20, 28))
        d = ImageDraw.Draw(sheet)
        for i, m in enumerate(manifest):
            x, y = (i % cols) * tw, (i // cols) * th
            with Image.open(m["src"]) as im:
                sheet.paste(ImageOps.fit(im.convert("RGB"), (tw - 8, th - 40)), (x + 4, y + 4))
            d.text((x + 8, y + th - 32), f"{Path(m['src']).name} | {m['beat_tag']}", fill=(240, 248, 255))
        sheet.save(SHEET, format="JPEG", quality=90)
    print(f"SAVED PD/WIKI: {len(manifest)}")


if __name__ == "__main__":
    main()
