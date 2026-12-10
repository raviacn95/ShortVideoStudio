"""Give every scene a licensed picture or an image prompt, then write the timeline, credits and a review page."""
from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any, Callable

from studio.research.sources import Asset

FPS, WIDTH, HEIGHT = 30, 1080, 1920
WORDS_PER_SECOND, MIN_SECONDS = 2.5, 3.0


def _words(text: str) -> list[str]:
    return [w for w in re.split(r"[\s.,;:!?()\[\]\"'/&_\-–—।]+", text.lower()) if w]


def matches(asset: Asset, query: str) -> bool:
    """The title names the query, words in the same order. Titles are all we check, so review the page."""
    wanted = " ".join(_words(query))
    return bool(wanted) and f" {wanted} " in f" {' '.join(_words(asset.title))} "


def _fits(asset: Asset, query: str, topic: str) -> bool:
    """A name's own Wikipedia pictures are trusted; a search hit needs the whole name, and two words of it."""
    if asset.source == "wikipedia":
        return True
    return (len(_words(query)) > 1 or query == topic) and matches(asset, query)


_SHELF_WORDS = {"maps": {"map", "maps", "plan", "atlas"}, "logos": {"logo", "logos", "emblem", "seal", "wordmark"}}


def belongs(asset: Asset, shelf: str) -> bool:
    """Searching "x map" also returns photos of x: a map or logo shelf keeps titles that say so."""
    return shelf not in _SHELF_WORDS or bool(_SHELF_WORDS[shelf] & set(_words(asset.title)))


def _named(name: str, text: str) -> bool:
    """Hindi compounds are written joined or spaced ("हवामहल", "हवा महल"), so ignore spaces there."""
    if name.isascii():
        return name.lower() in text.lower()
    return name.replace(" ", "") in text.replace(" ", "")


def prompt(topic: str, text: str) -> str:
    return (f"Documentary still about {topic}: {text.strip()[:240]} "
            "Photorealistic, natural light, 9:16 vertical, no text, no logos.")


def plan_scenes(topic: str, lines: list[str], names: list[str] | dict[str, str],
                find: Callable[[str], list[Asset]]) -> list[dict[str, Any]]:
    """`names` maps a name as it appears in the scene to the English name to search for."""
    pairs = names if isinstance(names, dict) else {name: name for name in names}
    used: set[str] = set()
    clips, at = [], 0.0
    for number, text in enumerate(lines, 1):
        mentioned = sorted((n for n in pairs if _named(n, text)), key=len, reverse=True)
        queries = [pairs[n] for n in mentioned]
        # the subject goes first when the scene names it, and is no stand-in for another named thing
        if topic in queries or topic.lower() in text.lower():
            queries = [topic, *(q for q in queries if q != topic)]
        elif not queries:
            queries = [topic]
        chosen, query = None, queries[0]
        for candidate in queries:
            chosen = next((a for a in find(candidate)
                           if a.usable and a.url not in used and _fits(a, candidate, topic)), None)
            if chosen:
                query = candidate
                break
        if chosen:
            used.add(chosen.url)
        seconds = round(max(MIN_SECONDS, len(text.split()) / WORDS_PER_SECOND), 2)
        clips.append({"n": number, "start": round(at, 2), "duration": seconds, "text": text, "query": query,
                      "media": chosen.as_dict() if chosen else None,
                      "image_prompt": None if chosen else prompt(topic, text)})
        at += seconds
    return clips


def credit_line(media: dict[str, Any]) -> str:
    return f"{media['title']} — {media['creator'] or 'unknown author'}, {media['license']}, {media['page']}"


def _link(url: str, label: str) -> str:
    if not url.startswith("https://"):
        return html.escape(label)
    return f'<a href="{html.escape(url)}" target="_blank" rel="noreferrer">{html.escape(label)}</a>'


def _card(asset: dict[str, Any]) -> str:
    thumb = str(asset.get("thumb") or "")
    picture = (f'<img loading="lazy" referrerpolicy="no-referrer" src="{html.escape(thumb)}" alt="">'
               if thumb.startswith("https://") else "")
    verdict = "free to use" if asset["usable"] else "check rights"
    return (f"<figure>{picture}<figcaption>{_link(str(asset['page']), str(asset['title']) or 'open')}<br>"
            f"{html.escape(asset['source'])} · {html.escape(asset['license'])} · {verdict}</figcaption></figure>")


def _report(research: dict[str, Any], clips: list[dict[str, Any]], library: dict[str, list[Asset]],
            problems: list[str]) -> str:
    scenes = "".join(
        f"<section><h3>{c['n']}. {html.escape(c['text'])}</h3>"
        + (_card(c["media"]) if c["media"] else f"<p>No free match. Image prompt: {html.escape(c['image_prompt'])}</p>")
        + "</section>" for c in clips)
    shelves = "".join(f"<h2>{html.escape(name.title())} ({len(items)})</h2><div class=grid>"
                      + "".join(_card(a.as_dict()) for a in items) + "</div>"
                      for name, items in library.items() if items)
    dated = "".join(f"<li><b>{e['year']}</b> {html.escape(e['text'])}</li>" for e in research["timeline"])
    trouble = "".join(f"<li>{html.escape(p)}</li>" for p in problems)
    return (
        "<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
        f"<title>{html.escape(research['title'])}</title><style>body{{font:15px system-ui;margin:16px;max-width:900px}}"
        "img{max-width:100%;max-height:220px;display:block}figure{margin:0 0 12px;max-width:280px}"
        "figcaption{font-size:12px}.grid{display:flex;flex-wrap:wrap;gap:12px}</style>"
        f"<h1>{html.escape(research['title'])}</h1><p>{_link(research['page'], 'Wikipedia article')}. "
        "Pictures were matched by their titles only: look at each before using it.</p>"
        f"<h2>Scenes</h2>{scenes}<h2>Timeline</h2><ul>{dated}</ul>{shelves}"
        + (f"<h2>Not searched or failed</h2><ul>{trouble}</ul>" if trouble else ""))


def write_outputs(out: Path, research: dict[str, Any], clips: list[dict[str, Any]],
                  library: dict[str, list[Asset]], problems: list[str]) -> None:
    out.mkdir(parents=True, exist_ok=True)
    keep = {k: v for k, v in research.items() if k != "extract"}
    files = {
        "research.json": {**keep, "problems": problems,
                          "library": {name: [a.as_dict() for a in items] for name, items in library.items()}},
        "timeline.json": {"title": research["title"], "fps": FPS, "resolution": [WIDTH, HEIGHT], "clips": clips},
    }
    for name, data in files.items():
        (out / name).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    credits = [credit_line(c["media"]) for c in clips if c["media"]]
    credits.append(f"Research: Wikipedia, CC BY-SA, {research['page']}")
    (out / "credits.txt").write_text("\n".join(credits) + "\n", encoding="utf-8")
    (out / "report.html").write_text(_report(research, clips, library, problems), encoding="utf-8")
