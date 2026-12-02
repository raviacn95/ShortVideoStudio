"""
find_specific_assets.py
Discovers exact video and photographic assets on Wikimedia Commons.
"""
from __future__ import annotations

import requests

headers = {"User-Agent": "VisualEvidenceEngine/2.0 (documentary.studio.ai@gmail.com)"}
url_api = "https://commons.wikimedia.org/w/api.php"


def search(q: str, is_vid: bool = False):
    print(f"\n--- Search: '{q}' (vid={is_vid}) ---")
    ftype = "video" if is_vid else "bitmap"
    params = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrnamespace": "6",
        "gsrsearch": f"{q} filetype:{ftype}",
        "gsrlimit": "10",
        "prop": "imageinfo",
        "iiprop": "url|size|mime",
        "iiurlwidth": "1280",
    }
    r = requests.get(url_api, params=params, headers=headers, timeout=20)
    pages = r.json().get("query", {}).get("pages", {})
    for pid, p in pages.items():
        title = p.get("title", "")
        info = p.get("imageinfo", [{}])[0]
        size = info.get("size", 0)
        url = info.get("thumburl", "") or info.get("url", "")
        print(f"  • {title} ({size:,} B) -> {url[:80]}")


def category_members(cat: str):
    print(f"\n--- Category: '{cat}' ---")
    params = {
        "action": "query",
        "format": "json",
        "list": "categorymembers",
        "cmtitle": f"Category:{cat}",
        "cmnamespace": "6",
        "cmlimit": "15",
    }
    r = requests.get(url_api, params=params, headers=headers, timeout=20)
    members = r.json().get("query", {}).get("categorymembers", [])
    for m in members:
        print(f"  • {m.get('title')}")


def main():
    category_members("Videos of Burj Khalifa")
    category_members("Videos of Dubai")
    search("Dubai webm", is_vid=True)
    search("Jebel Ali", is_vid=False)
    search("Port of Jebel Ali", is_vid=False)
    search("Dubai Creek", is_vid=False)


if __name__ == "__main__":
    main()
