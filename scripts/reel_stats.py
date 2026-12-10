"""Track views per reel and per genre, so the "which story type works" answer updates itself after every post.

    python scripts/reel_stats.py snapshot [--account explainit60] [--show]   # read the reels grid, append to the CSV
    python scripts/reel_stats.py tag CODE GENRE [--title TEXT]               # label one reel by its code (the /reel/CODE/ part)
    python scripts/reel_stats.py report [--min-reels 2]                      # median/best views per genre, newest snapshot

Files (runs/stats/): reel_stats.csv (date, code, views, hint), genres.csv (code, genre, title),
genre_rules.json (keyword -> genre guesses applied to the tile's text when a reel has no tag).

`snapshot` is READ-ONLY: it opens instagram.com/<account>/reels/ in the same headless Chrome profile that
post_instagram_web.py signs in with, scrolls the grid and reads each tile's view count. It does not log in (run
post_instagram_web.py --show once if the profile is signed out), does not click, like or post, and stops if Instagram
asks for a check. Instagram can change its page at any time, which breaks the reading, not the saved history. Instagram's
terms restrict automated tools: run it about once a day at most. Samples are small: read the report as a lean, not proof.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATS_DIR = ROOT / "runs" / "stats"
PROFILE = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "ExplainIt" / "instagram-web"
DEFAULT_RULES = {
    "survival": ["survive", "stranded", "trapped", "rescue", "engine", "fuel", "apollo", "glider", "crash"],
    "crime": ["murder", "police", "case", "burnt", "policy", "insurance", "arrest"],
    "business": ["company", "tata", "asus", "sensex", "chai", "startup", "founder", "revenue"],
    "tech": ["github", "repo", "ai tools", "models", "prompt", "code"],
    "space": ["nasa", "saturn", "moon", "space", "rocket", "mars"],
    "comedy": ["comedy", "funny", "bhojpuri", "joke"],
}
GRID_SCRIPT = """() => [...document.querySelectorAll('a[href*="/reel/"]')].map(a => ({
  href: a.getAttribute('href'), text: a.innerText || '', hint: (a.querySelector('img')||{}).alt || ''}))"""


def parse_count(text: str) -> int | None:
    """'513' -> 513, '1.2K' -> 1200, '3,4M' -> 3400000; None when no count is present."""
    for token in reversed(re.findall(r"\d[\d.,]*\s*[KkMm]?", text)):
        token = token.strip().replace(" ", "")
        suffix = token[-1].lower() if token[-1] in "KkMm" else ""
        number = token.rstrip("KkMm").replace(",", ".") if suffix else token.replace(",", "")
        try:
            return int(round(float(number) * {"k": 1_000, "m": 1_000_000}.get(suffix, 1)))
        except ValueError:
            continue
    return None


def reel_code(href: str) -> str | None:
    match = re.search(r"/reel/([\w-]+)", href or "")
    return match.group(1) if match else None


def tiles_to_rows(tiles: list[dict], day: str) -> list[dict]:
    rows, seen = [], set()
    for tile in tiles:
        code, views = reel_code(tile.get("href", "")), parse_count(tile.get("text", ""))
        if code and views is not None and code not in seen:
            seen.add(code)
            rows.append({"date": day, "code": code, "views": views, "hint": " ".join(tile.get("hint", "").split())[:160]})
    return rows


def append_rows(path: Path, rows: list[dict]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = not path.exists()
    existing = {(r["date"], r["code"]) for r in read_csv(path)} if not fresh else set()
    new = [r for r in rows if (r["date"], r["code"]) not in existing]
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["date", "code", "views", "hint"])
        if fresh:
            writer.writeheader()
        writer.writerows(new)
    return len(new)


def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def load_rules(path: Path) -> dict[str, list[str]]:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return DEFAULT_RULES


def guess_genre(hint: str, rules: dict[str, list[str]]) -> str:
    low = hint.lower()
    best, hits = "untagged", 0
    for genre, words in rules.items():
        score = sum(w.lower() in low for w in words)
        if score > hits:
            best, hits = genre, score
    return best


def latest_snapshot(rows: list[dict]) -> dict[str, dict]:
    """Newest row per reel code."""
    out: dict[str, dict] = {}
    for row in sorted(rows, key=lambda r: r["date"]):
        out[row["code"]] = row
    return out


def summarize(stats: list[dict], tags: dict[str, str], rules: dict[str, list[str]]) -> list[dict]:
    by_genre: dict[str, list[int]] = {}
    for code, row in latest_snapshot(stats).items():
        genre = tags.get(code) or guess_genre(row.get("hint", ""), rules)
        by_genre.setdefault(genre, []).append(int(row["views"]))
    return sorted(({"genre": g, "reels": len(v), "median": statistics.median(v), "best": max(v), "total": sum(v)}
                   for g, v in by_genre.items()), key=lambda r: -r["median"])


CAPTION_SCRIPT = """() => (document.querySelector('meta[property="og:title"]')||{}).content || ''
  + ' ' + ((document.querySelector('meta[property="og:description"]')||{}).content || '')"""
MAX_CAPTIONS_PER_RUN = 30


def scrape(account: str, show: bool, known: dict[str, str]) -> tuple[list[dict], dict[str, str]]:
    """Grid tiles plus the caption text, from each reel's own page, of reels whose caption is not known yet."""
    from playwright.sync_api import sync_playwright
    PROFILE.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as play:
        context = play.chromium.launch_persistent_context(str(PROFILE), channel="chrome", headless=not show, locale="en-US",
                                                          viewport={"width": 1280, "height": 900})
        try:
            page = context.pages[0] if context.pages else context.new_page()
            page.goto(f"https://www.instagram.com/{account}/reels/", wait_until="domcontentloaded")
            page.wait_for_timeout(4000)
            if any(w in page.url for w in ("/accounts/login", "/challenge")):
                raise RuntimeError("Instagram asks to sign in or verify: run post_instagram_web.py --show once, then retry")
            tiles: list[dict] = []
            for _ in range(8):                                   # scroll a few screens so older reels load
                tiles = page.evaluate(GRID_SCRIPT)
                page.mouse.wheel(0, 2400)
                page.wait_for_timeout(1200)
            captions: dict[str, str] = {}
            need = {reel_code(t.get("href", "")) for t in tiles} - {None} - {c for c, h in known.items() if h}
            for code in sorted(need)[:MAX_CAPTIONS_PER_RUN]:
                page.goto(f"https://www.instagram.com/reel/{code}/", wait_until="domcontentloaded")
                page.wait_for_timeout(2500)
                captions[code] = " ".join(page.evaluate(CAPTION_SCRIPT).split())[:300]
            return tiles, captions
        finally:
            context.close()


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", type=Path, default=STATS_DIR)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("snapshot")
    s.add_argument("--account", default="explainit60")
    s.add_argument("--show", action="store_true")
    t = sub.add_parser("tag")
    t.add_argument("code")
    t.add_argument("genre")
    t.add_argument("--title", default="")
    r = sub.add_parser("report")
    r.add_argument("--min-reels", type=int, default=1)
    a = ap.parse_args(argv)
    stats_path, tag_path = a.dir / "reel_stats.csv", a.dir / "genres.csv"

    if a.cmd == "snapshot":
        known = {code: row.get("hint", "") for code, row in latest_snapshot(read_csv(stats_path)).items()}
        try:
            tiles, captions = scrape(a.account, a.show, known)
        except RuntimeError as error:
            print(f"STOPPED: {error}")
            return 1
        rows = tiles_to_rows(tiles, dt.date.today().isoformat())
        for row in rows:                                       # a reel keeps the caption it was given once
            row["hint"] = row["hint"] or captions.get(row["code"]) or known.get(row["code"], "")
        if not rows:
            print("STOPPED: no reel tiles with view counts were read (signed out, or Instagram changed its page)")
            return 1
        print(f"read {len(rows)} reels, saved {append_rows(stats_path, rows)} new row(s) to {stats_path}")
        return 0
    if a.cmd == "tag":
        a.dir.mkdir(parents=True, exist_ok=True)
        tags = {r["code"]: r for r in read_csv(tag_path)}
        tags[a.code] = {"code": a.code, "genre": a.genre, "title": a.title or tags.get(a.code, {}).get("title", "")}
        with tag_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=["code", "genre", "title"])
            writer.writeheader()
            writer.writerows(tags.values())
        print(f"tagged {a.code} as {a.genre}")
        return 0
    stats = read_csv(stats_path)
    if not stats:
        print("no snapshots yet: run `snapshot` first")
        return 1
    tags = {r["code"]: r["genre"] for r in read_csv(tag_path)}
    table = [row for row in summarize(stats, tags, load_rules(a.dir / "genre_rules.json")) if row["reels"] >= a.min_reels]
    print(f"{'genre':12} {'reels':>5} {'median':>8} {'best':>8} {'total':>8}")
    for row in table:
        print(f"{row['genre']:12} {row['reels']:>5} {row['median']:>8.0f} {row['best']:>8} {row['total']:>8}")
    print("Small samples and different posting times: treat as a lean, not proof.")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
