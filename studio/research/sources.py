"""Free media searches. Each hit carries its licence; only reusable ones are ever placed in a timeline."""
from __future__ import annotations

import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, replace
from typing import Any, Callable

USER_AGENT = "ShortVideoStudio/1.0 (documentary media research)"
MIN_SIDE = 200  # narrower pictures in an article are arrows and badges
USABLE = {"cc0", "pdm", "by", "by-sa", "pexels", "pixabay"}  # by and by-sa need the credit line


@dataclass(frozen=True)
class Asset:
    kind: str  # photo, video, map, logo or page
    source: str
    title: str
    url: str
    page: str
    thumb: str = ""
    creator: str = ""
    license: str = "unknown"
    note: str = ""

    @property
    def usable(self) -> bool:
        return self.license in USABLE

    def as_dict(self) -> dict[str, Any]:
        return {**asdict(self), "usable": self.usable}


Source = tuple[str, Callable[[str], list[Asset]]]


WIKI_GAP_S = 0.8  # Wikimedia refuses bursts (HTTP 429)
_last_wiki_call = 0.0


def pace(url: str) -> None:
    global _last_wiki_call
    host = urllib.parse.urlsplit(url).hostname or ""
    if not host.endswith(("wikimedia.org", "wikipedia.org")):
        return
    wait = WIKI_GAP_S - (time.monotonic() - _last_wiki_call)
    if wait > 0:
        time.sleep(wait)
    _last_wiki_call = time.monotonic()


def get_json(url: str, headers: dict[str, str] | None = None, body: dict[str, Any] | None = None) -> dict[str, Any]:
    request = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8") if body else None,
        headers={"User-Agent": USER_AGENT, "Content-Type": "application/json", **(headers or {})})
    for attempt in (1, 2, 3):
        pace(url)
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                data = json.loads(response.read().decode("utf-8"))
            return data if isinstance(data, dict) else {}
        except urllib.error.HTTPError as error:
            if error.code != 429 or attempt == 3:
                raise
            asked = str(error.headers.get("Retry-After") or "") if error.headers else ""
            time.sleep(min(int(asked), 30) if asked.isdigit() else 5 * attempt)
    return {}


def licence(name: str) -> str:
    text = re.sub(r"\s+", " ", name or "").strip().lower()
    if text.startswith("public domain") or text in ("pd", "pdm"):
        return "pdm"
    if text.startswith("cc0"):
        return "cc0"
    match = re.fullmatch(r"cc[ -](by(?:-sa)?)( [\d.]+.*)?", text)
    if match:
        return match.group(1)
    return text.removeprefix("cc ").removeprefix("cc-") or "unknown"


def _plain(value: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", value or "")).strip()


def _secure(assets: list[Asset]) -> list[Asset]:
    return [a for a in assets if a.url.startswith("https://")]


def _untracked(url: str) -> str:
    return url.split("?utm_", 1)[0]


def parse_commons(body: dict[str, Any], kind: str) -> list[Asset]:
    assets = []
    for row in ((body.get("query") or {}).get("pages") or {}).values():
        info = (row.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata") or {}
        mime = str(info.get("mime") or "")
        if not mime.startswith(("image/", "video/", "application/ogg")):
            continue
        assets.append(Asset(
            kind if mime.startswith("image/") else "video", "commons",
            str(row.get("title") or "").removeprefix("File:").rsplit(".", 1)[0],
            _untracked(str(info.get("url") or "")), str(info.get("descriptionurl") or ""),
            _untracked(str(info.get("thumburl") or "")),
            _plain((meta.get("Artist") or {}).get("value", "")),
            licence(_plain((meta.get("LicenseShortName") or {}).get("value", "")))))
    return _secure(assets)


_FURNITURE = re.compile(r"commons-logo|question book|ambox|edit-|wiki|padlock|folder|symbol|crystal|nuvola|icon|^(?:increase|decrease|steady)\d*$|arrow", re.I)


def article_assets(body: dict[str, Any]) -> list[Asset]:
    """Pictures a Wikipedia article itself uses, without the site's own badges and icons."""
    pages = (body.get("query") or {}).get("pages") or {}
    real = {key: row for key, row in pages.items()
            if (row.get("imageinfo") or [{}])[0].get("width", MIN_SIDE) >= MIN_SIDE
            or "logo" in str(row.get("title") or "").lower()}
    return [replace(a, source="wikipedia") for a in parse_commons({"query": {"pages": real}}, "photo")
            if not _FURNITURE.search(a.title)]


def parse_openverse(body: dict[str, Any]) -> list[Asset]:
    return _secure([Asset(
        "photo", "openverse", str(row.get("title") or ""), str(row.get("url") or ""),
        str(row.get("foreign_landing_url") or ""), str(row.get("thumbnail") or ""), str(row.get("creator") or ""),
        licence(str(row.get("license") or ""))) for row in body.get("results") or []])


def parse_pixabay(body: dict[str, Any]) -> list[Asset]:
    return _secure([Asset(
        "photo", "pixabay", str(hit.get("tags") or ""), str(hit.get("largeImageURL") or ""),
        str(hit.get("pageURL") or ""), str(hit.get("previewURL") or ""), str(hit.get("user") or ""), "pixabay")
        for hit in body.get("hits") or []])


def parse_archive(body: dict[str, Any]) -> list[Asset]:
    assets = []
    for doc in (body.get("response") or {}).get("docs") or []:
        name = str(doc.get("identifier") or "")
        if not re.fullmatch(r"[\w.\-]+", name):
            continue
        page = f"https://archive.org/details/{name}"
        assets.append(Asset("video" if doc.get("mediatype") == "movies" else "photo", "internet-archive",
                            str(doc.get("title") or name), page, page, f"https://archive.org/services/img/{name}",
                            str(doc.get("creator") or ""), "check",
                            f"uploader's claim: {doc.get('licenseurl') or 'no licence'}"))
    return assets


def parse_loc(body: dict[str, Any]) -> list[Asset]:
    assets = []
    for row in body.get("results") or []:
        images = row.get("image_url") or []
        page = str(row.get("url") or "")
        thumb = str(images[0]) if images else ""
        assets.append(Asset("photo", "library-of-congress", str(row.get("title") or ""), page, page,
                            "https:" + thumb if thumb.startswith("//") else thumb, "", "check",
                            "rights are stated on the item page"))
    return _secure(assets)


def parse_firecrawl(body: dict[str, Any]) -> list[Asset]:
    data = body.get("data") or {}
    pages = [Asset("page", "firecrawl", str(r.get("title") or r.get("url") or ""), str(r.get("url") or ""),
                   str(r.get("url") or ""), note=str(r.get("description") or "")) for r in data.get("web") or []]
    images = [Asset("photo", "firecrawl", str(r.get("title") or ""), str(r.get("imageUrl") or ""),
                    str(r.get("url") or ""), str(r.get("imageUrl") or ""), note="rights unknown")
              for r in data.get("images") or []]
    return _secure(pages + images)


def commons(query: str, kind: str = "photo") -> list[Asset]:
    search = f"{query} filetype:video" if kind == "video" else f"{query} filetype:bitmap|drawing"
    return parse_commons(get_json("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
        "action": "query", "format": "json", "generator": "search", "gsrsearch": search, "gsrnamespace": 6,
        "gsrlimit": 12, "prop": "imageinfo", "iiprop": "url|mime|extmetadata", "iiurlwidth": 640})), kind)


_IMAGE_INFO = {"action": "query", "format": "json", "prop": "imageinfo", "iiprop": "url|mime|size|extmetadata",
               "iiurlwidth": 640}


def _wikipedia(**params: Any) -> dict[str, Any]:
    return get_json("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params))


def lead_picture(title: str) -> list[Asset]:
    """The free picture at the top of the English article with this name."""
    pages = (_wikipedia(action="query", format="json", titles=title, redirects=1, prop="pageimages",
                        piprop="name", pilicense="free").get("query") or {}).get("pages") or {}
    names = [p["pageimage"] for p in pages.values() if p.get("pageimage")]
    return article_assets(_wikipedia(**_IMAGE_INFO, titles=f"File:{names[0]}")) if names else []


def article_pictures(title: str) -> list[Asset]:
    return article_assets(_wikipedia(**_IMAGE_INFO, titles=title, redirects=1, generator="images", gimlimit=30))


def openverse(query: str) -> list[Asset]:
    return parse_openverse(get_json("https://api.openverse.org/v1/images/?" + urllib.parse.urlencode(
        {"q": query, "license": "cc0,pdm,by,by-sa", "page_size": 12})))


def archive(query: str) -> list[Asset]:
    words = re.sub(r"[^\w ]", " ", query)
    return parse_archive(get_json("https://archive.org/advancedsearch.php?" + urllib.parse.urlencode([
        ("q", f"title:({words}) AND mediatype:(movies OR image)"), ("rows", 8), ("output", "json"),
        *[("fl[]", f) for f in ("identifier", "title", "creator", "licenseurl", "mediatype")]])))


def library_of_congress(query: str) -> list[Asset]:
    return parse_loc(get_json("https://www.loc.gov/photos/?" + urllib.parse.urlencode(
        {"q": query, "fo": "json", "c": 8})))


def pexels(query: str, key: str) -> list[Asset]:
    from studio.visuals.freestock import parse_pexels

    body = get_json("https://api.pexels.com/v1/search?" + urllib.parse.urlencode(
        {"query": query, "orientation": "portrait", "per_page": 12}), {"Authorization": key})
    return [Asset("photo", "pexels", s.title, s.url, s.page, s.url, s.creator, "pexels") for s in parse_pexels(body)]


def pixabay(query: str, key: str) -> list[Asset]:
    return parse_pixabay(get_json("https://pixabay.com/api/?" + urllib.parse.urlencode(
        {"key": key, "q": query, "per_page": 12})))


def stock_videos(query: str, pexels_key: str, pixabay_key: str) -> list[Asset]:
    from studio.visuals.stockvideo import search_clips

    return [Asset("video", c.source, c.title, c.url, c.page, "", c.creator, c.license)
            for c in search_clips(query, pexels_key, pixabay_key)]


def firecrawl(query: str, key: str) -> list[Asset]:
    return parse_firecrawl(get_json("https://api.firecrawl.dev/v2/search", {"Authorization": f"Bearer {key}"},
                                    {"query": query, "limit": 8, "sources": ["web", "images"]}))


def search(query: str, chosen: list[Source]) -> tuple[list[Asset], list[str]]:
    """Ask every source; one that fails is reported, never hidden, and the others still answer."""
    found: list[Asset] = []
    problems: list[str] = []
    for name, ask in chosen:
        try:
            found += ask(query)
        except (OSError, ValueError) as error:
            problems.append(f"{name}: {error}")
    return found, problems
