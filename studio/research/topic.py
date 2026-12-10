"""Research a topic from Wikipedia: article, dated timeline, linked entities and scene lines. No model needed."""
from __future__ import annotations

import re
import urllib.parse
from typing import Any, Callable

from studio.research.sources import get_json

_YEAR = re.compile(r"(?<![\d,.])(1[0-9]{3}|20[0-9]{2})(?![\d,])")


def sentences(text: str) -> list[str]:
    body = re.sub(r"^=+.*?=+\s*$|==+[^=\n]*==+", "\n", text or "", flags=re.M)
    parts = re.split(r"(?<=[.!?।])\s+|\n+", body)
    return [p.strip() for p in parts if p.strip()]


def timeline(text: str, limit: int = 20) -> list[dict[str, Any]]:
    events: dict[str, int] = {}
    for sentence in sentences(text):
        found = _YEAR.search(sentence)
        if found and len(sentence) < 320 and len(sentence.split()) >= 4:
            events.setdefault(sentence, int(found.group(1)))
    ordered = sorted(events.items(), key=lambda item: item[1])
    return [{"year": year, "text": text} for text, year in ordered[:limit]]


def entities(text: str, links: list[str], limit: int = 15) -> list[str]:
    """Linked article titles that the text mentions, most mentioned first."""
    counted = []
    for link in links:
        name = re.sub(r"\s*\(.*?\)$", "", link).strip()
        if len(name) < 3 or name.isdigit():
            continue
        count = text.count(name)  # case matters: "conglomerate" in a sentence is a word, not a name
        if count:
            counted.append((count, len(name), name))
    return [name for _, _, name in sorted(counted, reverse=True)[:limit]]


def scenes(script: str, research: dict[str, Any], limit: int = 10) -> list[str]:
    """One scene per sentence of the user's script; without one, the opening line then the dated events."""
    if script.strip():
        return sentences(script)
    opening = sentences(research["extract"])[:1]
    dated = [event["text"] for event in research["timeline"] if event["text"] not in opening]
    return (opening + dated)[:limit]


def _api(lang: str, get: Callable[..., dict[str, Any]], **params: Any) -> dict[str, Any]:
    query = urllib.parse.urlencode({"action": "query", "format": "json", "formatversion": 2, **params})
    return get(f"https://{lang}.wikipedia.org/w/api.php?{query}").get("query") or {}


def english_names(names: list[str], lang: str, get: Callable[..., dict[str, Any]] = get_json) -> dict[str, str]:
    """English titles for Hindi (or other) article names, so media searches find captions."""
    if lang == "en" or not names:
        return {name: name for name in names}
    data = _api(lang, get, prop="langlinks", lllang="en", lllimit=500, redirects=1, titles="|".join(names[:40]))
    moved = {r["to"]: r["from"] for r in data.get("redirects") or []}
    return {moved.get(p["title"], p["title"]): p["langlinks"][0]["title"]
            for p in data.get("pages") or [] if p.get("langlinks")}


def research(topic: str, lang: str = "en", get: Callable[..., dict[str, Any]] = get_json) -> dict[str, Any]:
    hits = _api(lang, get, list="search", srsearch=topic, srlimit=1).get("search") or []
    if not hits:
        raise ValueError(f"no {lang}.wikipedia article found for {topic!r}")
    title = hits[0]["title"]
    page = (_api(lang, get, prop="extracts|links", explaintext=1, titles=title, pllimit="max", plnamespace=0)
            .get("pages") or [{}])[0]
    extract = page.get("extract") or ""
    # the sections after these are lists of sources, not story
    extract = re.split(r"\n==+ *(?:References|External links|See also|Notes|सन्दर्भ|बाहरी कड़ियाँ) *==+", extract)[0]
    names = entities(extract, [link["title"] for link in page.get("links") or [] if link["title"] != title])
    return {
        "topic": topic, "lang": lang, "title": title, "extract": extract,
        "title_en": english_names([title], lang, get).get(title, topic),
        "page": f"https://{lang}.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
        "timeline": timeline(extract), "entities": names, "entities_en": english_names(names, lang, get),
    }
