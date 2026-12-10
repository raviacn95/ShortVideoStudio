"""Documentary media researcher: topic -> timeline -> scenes -> entities -> licensed media -> timeline.json.

Free sources: Wikipedia, Wikimedia Commons, Openverse, Internet Archive, Library of Congress. Pexels, Pixabay
and Firecrawl join when their key is in .env. Crawl4AI reads the extra pages you name. Nothing is downloaded:
the outputs hold links, licences and credits.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

from adapters import crawl4ai_pages
from studio.research import plan, sources, topic
from studio.research.sources import Asset

PER_SHELF = 12


def _keys() -> dict[str, str]:
    return {name: os.environ.get(f"{name.upper()}_API_KEY", "").strip() for name in ("pexels", "pixabay", "firecrawl")}


def _scene_sources(keys: dict[str, str]) -> list[sources.Source]:
    chosen: list[sources.Source] = [("wikimedia", sources.commons), ("openverse", sources.openverse)]
    if keys["pexels"]:
        chosen.append(("pexels", lambda q: sources.pexels(q, keys["pexels"])))
    if keys["pixabay"]:
        chosen.append(("pixabay", lambda q: sources.pixabay(q, keys["pixabay"])))
    return chosen


def _library(name: str, others: list[str], keys: dict[str, str]) -> tuple[dict[str, list[Asset]], list[str]]:
    shelves: dict[str, list[sources.Source]] = {
        "from the article": [("wikipedia article", sources.article_pictures)],
        "videos": [("wikimedia video", lambda q: sources.commons(q, "video"))],
        "maps": [("wikimedia maps", lambda q: sources.commons(f"{q} map", "map"))],
        "logos": [("wikipedia article", sources.article_pictures),
                  ("wikimedia logos", lambda q: sources.commons(f"{q} logo", "logo"))],
        "archives": [("internet archive", sources.archive), ("library of congress", sources.library_of_congress)],
    }
    problems = [f"{k} not searched: no {k.upper()}_API_KEY in .env" for k, v in keys.items() if not v]
    if keys["pexels"] or keys["pixabay"]:
        shelves["videos"].append(("stock video", lambda q: sources.stock_videos(q, keys["pexels"], keys["pixabay"])))
    if keys["firecrawl"]:
        shelves["web"] = [("firecrawl", lambda q: sources.firecrawl(q, keys["firecrawl"]))]
    found: dict[str, list[Asset]] = {}
    for shelf, chosen in shelves.items():
        items: list[Asset] = []
        # company logos: also those of the other names in the story
        for subject in [name, *others[:4]] if shelf == "logos" else [name]:
            hits, trouble = sources.search(subject, chosen)
            # map and logo searches return plenty that is neither: keep titles that name the subject
            items += [a for a in hits if plan.belongs(a, shelf)
                      and (shelf not in ("maps", "logos") or plan.matches(a, subject))]
            problems += [t for t in trouble if t not in problems]
        found[shelf] = items[:PER_SHELF]
    return found, problems


def run_research(name: str, out: Path, *, lang: str = "en", script: str = "", pages: list[str] | None = None,
                 max_scenes: int = 10) -> dict[str, Any]:
    keys = _keys()
    research = topic.research(name, lang)
    subject = research["title_en"]
    companies = [n for n in research["entities_en"].values() if len(n.split()) > 1]
    library, problems = _library(subject, companies, keys)
    chosen = _scene_sources(keys)

    @lru_cache(maxsize=None)
    def find(query: str) -> tuple[Asset, ...]:
        own = [("wikipedia", sources.lead_picture)]
        if query == subject:
            own.append(("wikipedia article", sources.article_pictures))
        items, trouble = sources.search(query, own + chosen)
        problems.extend(t for t in trouble if t not in problems)
        return tuple(items)

    lines = topic.scenes(script, research, max_scenes)
    names = dict(research["entities_en"])
    names.setdefault(research["title"], subject)
    clips = plan.plan_scenes(subject, lines, names, find)
    crawled, trouble = crawl4ai_pages.crawl(pages or [])
    if crawled:
        library["from your pages"] = crawled
    plan.write_outputs(out, research, clips, library, problems + trouble)
    return {"scenes": len(clips), "with_media": sum(1 for c in clips if c["media"]),
            "library": {k: len(v) for k, v in library.items()}, "problems": problems + trouble, "out": str(out)}


class MediaResearch:
    """Pipeline provider: job.params['research_topic'], optional 'research_script', 'research_pages', 'lang'."""

    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Any, stage: Any, ctx: Any) -> dict[str, str]:
        name = job.params.get("research_topic")
        if ctx.dry_run or not name:
            return {"media_research": "ready"}
        run_research(str(name), job.dir / "research", lang=str(job.params.get("lang") or "en"),
                     script=str(job.params.get("research_script") or ""),
                     pages=list(job.params.get("research_pages") or []))
        return {"media_research": "research/timeline.json"}
