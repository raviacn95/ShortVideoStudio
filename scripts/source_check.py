"""Check that every source in facts.tsv is alive and actually says what the claim says.

    python scripts/source_check.py runs/<name>/facts.tsv [--update] [--min-cover 0.6] [--cache DIR]

facts.tsv columns (tab separated): claim, source URL, checked(yes/no), note, keywords (optional, comma separated).
For each row the page is fetched (cached, polite, see net_cache.py) and the keywords are looked for in its text.
Keywords default to the numbers and Latin words of the claim, so a Hindi claim needs its own `keywords` column
(write the names, places and figures as they appear on the source page, e.g. "Pearson, Gimli, 1983, 69").

A row is PASS when at least --min-cover of its keywords appear, WEAK between 0.3 and that, FAIL below it or when the
page cannot be fetched. A claim is "double sourced" when two PASS rows with the same claim sit on different sites;
--update then writes checked=yes for those rows (it never writes yes for a single source). Exit code 1 on any FAIL.
Idea adapted from STORM/gpt-researcher source discipline; the matching is deliberately simple and is not proof:
a PASS means the page mentions the terms, not that it supports the claim, so read the WEAK/FAIL rows yourself.
"""
from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path
from typing import Callable
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from net_cache import FetchError, fetch  # noqa: E402

PASS, WEAK, FAIL = "PASS", "WEAK", "FAIL"
WEAK_FLOOR = 0.3
STOP = {"about", "after", "their", "there", "which", "would", "could", "other", "these", "those", "where", "while"}


def page_text(raw: bytes) -> str:
    text = raw.decode("utf-8", errors="ignore")
    text = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>", " ", text)
    text = html.unescape(re.sub(r"(?s)<[^>]+>", " ", text))
    return re.sub(r"\s+", " ", text).lower()


def keywords_for(claim: str, given: str) -> list[str]:
    if given.strip():
        return [k.strip().lower() for k in given.split(",") if k.strip()]
    found = re.findall(r"\d[\d,.]*|[a-z][a-z-]{4,}", claim.lower())
    return list(dict.fromkeys(k.rstrip(".,") for k in found if k not in STOP))


def site(url: str) -> str:
    parts = urlsplit(url).netloc.lower().split(".")
    return ".".join(parts[-2:]) if len(parts) >= 2 else ".".join(parts)


def check_row(row: list[str], get: Callable[[str], bytes], min_cover: float) -> dict:
    row = row + [""] * (5 - len(row))
    claim, url, _checked, _note, given = (c.strip() for c in row[:5])
    result = {"claim": claim, "url": url, "site": site(url), "status": FAIL, "cover": 0.0, "missing": [], "why": ""}
    if not url.startswith(("http://", "https://")):
        result["why"] = "no usable URL"
        return result
    try:
        text = page_text(get(url))
    except FetchError as error:
        result["why"] = str(error)
        return result
    words = keywords_for(claim, given)
    if not words:
        result["status"], result["why"] = WEAK, "claim has no Latin/number keywords: add a keywords column"
        return result
    hit = [w for w in words if w in text]
    result["cover"] = len(hit) / len(words)
    result["missing"] = [w for w in words if w not in text]
    result["status"] = PASS if result["cover"] >= min_cover else WEAK if result["cover"] >= WEAK_FLOOR else FAIL
    return result


def double_sourced(results: list[dict]) -> set[str]:
    sites: dict[str, set[str]] = {}
    for r in results:
        if r["status"] == PASS:
            sites.setdefault(r["claim"], set()).add(r["site"])
    return {claim for claim, s in sites.items() if len(s) >= 2}


def read_facts(path: Path) -> list[list[str]]:
    return [ln.split("\t") for ln in path.read_text(encoding="utf-8-sig").splitlines() if ln.strip() and not ln.startswith("#")]


def update_checked(path: Path, claims: set[str]) -> int:
    changed, out = 0, []
    for ln in path.read_text(encoding="utf-8-sig").splitlines():
        cols = ln.split("\t")
        if ln.strip() and not ln.startswith("#") and cols[0].strip() in claims and len(cols) >= 3 and cols[2].strip().lower() != "yes":
            cols[2], changed = "yes", changed + 1
        out.append("\t".join(cols))
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    return changed


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("facts", type=Path)
    ap.add_argument("--min-cover", type=float, default=0.6)
    ap.add_argument("--update", action="store_true", help="mark double-sourced claims checked=yes")
    ap.add_argument("--cache", type=Path, help="download cache (default: .source_cache next to facts.tsv)")
    a = ap.parse_args(argv)
    cache = a.cache or a.facts.parent / ".source_cache"
    rows = read_facts(a.facts)
    results = [check_row(r, lambda u: fetch(u, cache, ttl_days=7, min_gap_s=2.0, tries=3, timeout=60), a.min_cover) for r in rows]
    for n, r in enumerate(results, 1):
        extra = r["why"] or (f"missing {r['missing'][:5]}" if r["missing"] else "")
        print(f"{r['status']:4} {r['cover']:.0%} fact {n} [{r['site']}] {r['claim'][:60]} {extra}".rstrip())
    good = double_sourced(results)
    for claim in {r["claim"] for r in results} - good:
        print(f"NOTE single source (or none passing): {claim[:70]}")
    if a.update:
        print(f"marked {update_checked(a.facts, good)} row(s) checked=yes")
    failed = sum(1 for r in results if r["status"] == FAIL)
    print(f"{len(results)} rows, {sum(r['status'] == PASS for r in results)} pass, {failed} fail, {len(good)} double-sourced claims")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
