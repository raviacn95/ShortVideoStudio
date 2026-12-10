"""Collect pictures from web pages you name (company sites, press releases, government archives) with Crawl4AI.

unclecode/crawl4ai, Apache-2.0 with an attribution requirement. This product includes software developed by
UncleCode (https://x.com/unclecode) as part of the Crawl4AI project (https://github.com/unclecode/crawl4ai).

Set up once, in its own environment so the studio's Playwright is left alone:
    py -3.13 -m venv vendor/crawl4ai-venv
    vendor/crawl4ai-venv/Scripts/python -m pip install crawl4ai==0.9.6
It drives the installed Google Chrome, obeys robots.txt, and marks every picture "rights unknown".
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from urllib.parse import urljoin

from studio.research.sources import Asset

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / "vendor" / "crawl4ai-venv" / "Scripts" / "python.exe"
RUNNER = Path(__file__).with_name("crawl4ai_runner.py")
DATA = ROOT / "vendor" / "crawl4ai-data"
PER_PAGE = 40
# only what Windows and Chrome need: the studio's .env keys must not reach third-party code
_PASS = {"PATH", "PATHEXT", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "TEMP", "TMP", "USERPROFILE",
         "HOMEDRIVE", "HOMEPATH", "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "PROGRAMFILES", "PROGRAMFILES(X86)",
         "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE"}


def ready() -> list[str]:
    return [] if PYTHON.is_file() else ["crawl4ai is not installed (see adapters/crawl4ai_pages.py)"]


def crawl(urls: list[str], *, timeout_s: float = 300) -> tuple[list[Asset], list[str]]:
    bad = [u for u in urls if not u.startswith(("https://", "http://"))]
    if bad:
        raise ValueError(f"crawl4ai: not a web address: {', '.join(bad)}")
    if not urls:
        return [], []
    missing = ready()
    if missing:
        return [], missing
    env = {name: value for name, value in os.environ.items() if name.upper() in _PASS}
    env |= {"PYTHONUTF8": "1", "CRAWL4_AI_BASE_DIRECTORY": str(DATA)}
    DATA.mkdir(parents=True, exist_ok=True)
    try:
        done = subprocess.run([str(PYTHON), "-I", "-X", "utf8", str(RUNNER), *urls], env=env, capture_output=True,
                              text=True, encoding="utf-8", errors="replace", timeout=timeout_s)
    except subprocess.TimeoutExpired:
        return [], [f"crawl4ai: gave up after {timeout_s:.0f}s"]
    line = next((r for r in done.stdout.splitlines() if r.startswith("CRAWL4AI-JSON:")), "")
    if not line:
        return [], [f"crawl4ai failed: {(done.stderr or done.stdout)[-600:]}"]
    found: list[Asset] = []
    problems: list[str] = []
    for page in json.loads(line.removeprefix("CRAWL4AI-JSON:"))["pages"]:
        if not page["ok"]:
            problems.append(f"{page['url']}: {page.get('error') or 'could not be read'}")
        elif not page["images"]:
            problems.append(f"{page['url']}: no pictures found on this page")
        for image in page["images"][:PER_PAGE]:
            source = urljoin(page["url"], image["src"])
            if source.startswith("https://"):
                found.append(Asset("photo", "web-page", image["alt"] or "untitled", source, page["url"], source,
                                   note="rights unknown: ask the site before using"))
    return found, problems
