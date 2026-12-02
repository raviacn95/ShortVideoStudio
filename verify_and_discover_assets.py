"""
verify_and_discover_assets.py
Searches Wikimedia Commons API with deep metadata inspection (titles, page names, descriptions)
to find exact, authentic historical media for Dubai.
"""
from __future__ import annotations

import requests

headers = {"User-Agent": "VisualEvidenceEngine/2.0 (documentary.studio.ai@gmail.com)"}
url_api = "https://commons.wikimedia.org/w/api.php"


def inspect_search(query: str, is_video: bool = False, limit: int = 8):
    print(f"\n=======================================================")
    print(f"SEARCH QUERY: '{query}' (video={is_video})")
    print(f"=======================================================")
    ftype = "video" if is_video else "bitmap"
    params = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrnamespace": "6",
        "gsrsearch": f"{query} filetype:{ftype}",
        "gsrlimit": str(limit),
        "prop": "imageinfo",
        "iiprop": "url|size|mime",
        "iiurlwidth": "1280",
    }
    try:
        r = requests.get(url_api, params=params, headers=headers, timeout=20)
        pages = r.json().get("query", {}).get("pages", {})
        for pid, page in pages.items():
            title = page.get("title", "")
            info = page.get("imageinfo", [{}])[0]
            size = info.get("size", 0)
            url = info.get("url", "")
            thumb = info.get("thumburl", "")
            print(f"  • Title: {title}")
            print(f"    Size:  {size:,} bytes | URL: {url[:80]}...")
    except Exception as e:
        print(f"Error: {e}")


def main():
    # 1. Real Video of Burj Khalifa or Dubai
    inspect_search("Burj Khalifa fountain Dubai", is_video=True)
    inspect_search("Dubai skyline evening video", is_video=True)
    inspect_search("Dubai Marina skyline webm", is_video=True)

    # 2. Deira Clock Tower
    inspect_search("Deira Clock Tower Dubai")
    inspect_search("Clock Tower roundabout Deira Dubai")

    # 3. Sheikh Rashid bin Saeed Al Maktoum
    inspect_search("Rashid bin Saeed Al Maktoum")
    inspect_search("Sheikh Rashid Dubai")

    # 4. Jebel Ali Port
    inspect_search("Jebel Ali Port aerial container")
    inspect_search("Port of Jebel Ali DP World")

    # 5. Dubai Creek 1960s / historical
    inspect_search("Dubai Creek dhow 1960s")
    inspect_search("Dubai Creek boats historic")


if __name__ == "__main__":
    main()
