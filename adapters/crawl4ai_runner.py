"""Runs inside vendor/crawl4ai-venv: crawl the given pages and print their pictures as one JSON line."""
from __future__ import annotations

import asyncio
import json
import sys

from crawl4ai import AsyncWebCrawler, BrowserConfig, CacheMode, CrawlerRunConfig


async def main(urls: list[str]) -> None:
    pages = []
    browser = BrowserConfig(headless=True, channel="chrome", chrome_channel="chrome", verbose=False)
    run = CrawlerRunConfig(cache_mode=CacheMode.BYPASS, check_robots_txt=True, verbose=False)
    async with AsyncWebCrawler(config=browser) as crawler:
        for url in urls:
            result = await crawler.arun(url, config=run)
            images = [{"src": i.get("src") or "", "alt": i.get("alt") or i.get("desc") or ""}
                      for i in (result.media or {}).get("images", [])] if result.success else []
            pages.append({"url": url, "ok": bool(result.success), "images": images,
                          "error": "" if result.success else str(result.error_message)[:200]})
    print("CRAWL4AI-JSON:" + json.dumps({"pages": pages}))


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
