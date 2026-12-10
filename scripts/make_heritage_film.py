"""Make a narrated vertical film about Indian heritage sites, entirely on this PC.

    python scripts/make_heritage_film.py taj,hawamahal,mysore --lang hi
    python scripts/make_heritage_film.py konark,hampi,sanchi --captions redbar --music assets/music/track.mp3
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adapters import cinematic_film, heritage_film  # noqa: E402
from studio.config import load_config  # noqa: E402


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("sites", help="comma-separated diorama names, in the order to visit them")
    parser.add_argument("--lang", choices=heritage_film.LANGS, default="en")
    parser.add_argument("--captions", choices=cinematic_film.STYLES, default="highlighter")
    parser.add_argument("--music", type=Path, help="score to duck under the voice")
    parser.add_argument("--out", type=Path, help="project folder (default runs/heritage_film/<sites>_<lang>)")
    args = parser.parse_args(argv)
    sites = [site.strip() for site in args.sites.split(",") if site.strip()]
    folder = args.out or ROOT / "runs" / "heritage_film" / f"{'_'.join(sites)[:60]}_{args.lang}"
    if args.music and not args.music.is_file():
        parser.error(f"music file not found: {args.music}")
    started = time.time()
    try:
        heritage_film.story(sites, args.lang)
    except ValueError as error:
        parser.error(str(error))
    heritage_film.build_project(folder, sites, args.lang, load_config())
    print(f"pictures and voice ready ({time.time() - started:.0f}s); rendering the film...", flush=True)
    final = cinematic_film.render_film(folder, style=args.captions, music=args.music)
    print(f"{final} ({time.time() - started:.0f}s)\n{cinematic_film.CREDIT}")


if __name__ == "__main__":
    main()
