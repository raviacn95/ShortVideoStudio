#!/usr/bin/env python3
"""Make a 9:16 clip from the graph, map-route or stick-figure template. Free and local.

    python scripts/make_reel.py graph SPEC.json          # {"label": "...", "values": [..]}
    python scripts/make_reel.py map-route SPEC.json      # {"destination": "...", "minutes": 18, "distance": 6.4}
    python scripts/make_reel.py stick-new NAME           # new reel folder; --example for the finished one
    python scripts/make_reel.py stick-voice NAME --lang hi
    python scripts/make_reel.py stick-render NAME

Videos and reel folders go to runs/reels/.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adapters import reel_templates as rt  # noqa: E402

REELS = ROOT / "runs" / "reels"


def _reel(name: str) -> Path:
    return REELS / name if Path(name).name == name else Path(name)


def _speak(lang: str):
    from adapters.heritage_film import studio_voice
    from studio.config import load_config

    return studio_voice(lang, load_config(ROOT / "configs"))


def run(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("what", choices=(*rt.CHARTS, "stick-new", "stick-voice", "stick-render"))
    parser.add_argument("source", help="spec JSON for graph and map-route, reel name or folder otherwise")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--lang", choices=("en", "hi"), default="en")
    parser.add_argument("--example", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.what in rt.CHARTS:
            spec_file = Path(args.source)
            spec = json.loads(spec_file.read_text(encoding="utf-8-sig"))
            made = rt.render_chart(args.what, spec, args.out or REELS / f"{spec_file.stem}.mp4")
            note = "\nThe map is an invented city, not a real map." if args.what == "map-route" else ""
            print(f"{made}\n{rt.CREDIT}{note}")
        elif args.what == "stick-new":
            print(rt.new_reel(_reel(args.source), example=args.example))
        elif args.what == "stick-voice":
            print(f"voiced {rt.speak_script(_reel(args.source), _speak(args.lang))} words")
        else:
            reel = _reel(args.source)
            print(f"{rt.render_reel(reel, args.out or REELS / f'{reel.name}.mp4')}\n{rt.CREDIT}")
    except (OSError, ValueError, RuntimeError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(run(sys.argv[1:]))
