#!/usr/bin/env python3
"""Find photos, videos, archives, maps and logos for a documentary. Free sources; links only, no downloads.

    python scripts/research_media.py "Hawa Mahal"
    python scripts/research_media.py "हवा महल" --lang hi --script script.txt
    python scripts/research_media.py "Wadia Group" --page https://example.com/press

Writes runs/research/<topic>/: report.html (look here), timeline.json, research.json, credits.txt.
Pages given with --page are read with Crawl4AI (https://github.com/unclecode/crawl4ai, by UncleCode).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adapters.media_research import run_research  # noqa: E402
from studio.publish.tokens import load_env_file  # noqa: E402


def slug(text: str) -> str:
    return re.sub(r'[\s<>:"/\\|?*.]+', "_", text.strip()).strip("_")[:60] or "topic"


def run(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("topic")
    parser.add_argument("--lang", default="en", choices=("en", "hi"))
    parser.add_argument("--script", type=Path, help="your narration; one scene per sentence")
    parser.add_argument("--page", action="append", default=[], help="web page to collect pictures from")
    parser.add_argument("--scenes", type=int, default=10)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    load_env_file(ROOT / ".env")
    try:
        script = args.script.read_text(encoding="utf-8-sig") if args.script else ""
        done = run_research(args.topic, args.out or ROOT / "runs" / "research" / slug(args.topic), lang=args.lang,
                            script=script, pages=args.page, max_scenes=args.scenes)
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    print(f"{done['with_media']} of {done['scenes']} scenes have a free picture. Library: {done['library']}")
    for problem in done["problems"]:
        print(f"- {problem}")
    print(Path(done["out"]) / "report.html")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(run(sys.argv[1:]))
