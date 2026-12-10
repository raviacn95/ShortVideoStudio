"""Fill the two weak stills: a real Fort tower, and a bank building that is not Kamathipura."""
from __future__ import annotations

import json
from pathlib import Path

from fetch_opera_house_media import _commons_search_files, _download

PHOTO = Path("assets/crime_harshad_1992/press_photos")
MANIFEST = Path("assets/crime_harshad_1992/press_manifest.json")


def pick(query: str, seen: set[str], ban: str = "") -> dict | None:
    cands = _commons_search_files(query, limit=12)
    cands.sort(key=lambda c: c["width"] * c["height"], reverse=True)
    for c in cands:
        if c["mime"] != "image/jpeg" or c["url"] in seen:
            continue
        if min(c["width"], c["height"]) < 700 or c["size"] > 18_000_000:
            continue
        if ban and ban in c["title"].lower():
            continue
        return c
    return None


def save(name: str, picked: dict, manifest: list, seen: set[str]) -> None:
    dest = PHOTO / name
    if not _download(picked["url"], dest):
        raise SystemExit(f"download failed {name}")
    manifest[:] = [m for m in manifest if not str(m["src"]).endswith(name)]
    manifest.append({
        "src": str(dest.resolve()),
        "url": picked["url"],
        "title": picked["title"],
        "license": picked["license"],
        "attribution": picked["attribution"],
        "w": picked["width"],
        "h": picked["height"],
    })
    seen.add(picked["url"])
    print(f"saved {name}: {picked['title'][:70]}")


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    seen = {m["url"] for m in manifest}
    tower = pick("Phiroze Jeejeebhoy Towers Mumbai", seen, ban="kamathipura")
    if tower:
        save("press_02.jpg", tower, manifest, seen)
    bank = None
    for q in ("State Bank of India Mumbai", "SBI Mumbai building", "Reserve Bank of India New Delhi"):
        bank = pick(q, seen)
        if bank:
            break
    if not bank:
        raise SystemExit("no bank photo")
    save("press_05.jpg", bank, manifest, seen)
    MANIFEST.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("photos", len(list(PHOTO.glob('press_*.jpg'))))


if __name__ == "__main__":
    main()
