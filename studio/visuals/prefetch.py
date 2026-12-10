"""Fetch a writer file's AI stills into the shared cache while story and voice run.

    python -m studio.visuals.prefetch --series paradox_stickman runs/writer/a.json

The visuals stage then finds every picture cached and starts rendering at once.
Prompts are built exactly as the visuals stage builds them (series style + character
token), so the cache keys match. With a fast free source (Cloudflare Workers AI daily quota,
or a Pollinations key) every still is fetched in parallel; otherwise anonymous Pollinations
serves one per 45 s, hook first, and a line's second shot becomes a punch-in crop.
"""
from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from adapters.freestock import _keyed, ai_cache_file, ai_prompt_text, ai_workers, series_style
from studio.story.writer_board import load

FETCH_ATTEMPTS = 6


def wanted_prompts(data: dict[str, Any], style: str, keyed: bool) -> list[str]:
    """Full prompt texts not yet cached, in beat order (first shots before second shots)."""
    images = data.get("ai_images") or {}
    firsts: list[str] = []
    seconds: list[str] = []
    for key in sorted(images, key=lambda k: int(k)):
        value = images[key]
        shots = value if isinstance(value, list) else [value]
        if shots and str(shots[0]).strip():
            firsts.append(ai_prompt_text(style, str(shots[0])))
        if keyed and len(shots) > 1 and str(shots[1]).strip():
            seconds.append(ai_prompt_text(style, str(shots[1])))
    out: list[str] = []
    for text in [*firsts, *seconds]:
        if text not in out and not ai_cache_file(text).is_file():
            out.append(text)
    return out


def _fetch(text: str) -> bool:
    from adapters.ai_stills import fetch

    dest = ai_cache_file(text)
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        fetch(text, 0, dest, attempts=FETCH_ATTEMPTS)
    except Exception:  # noqa: BLE001 - the visuals stage retries a missing still on its own
        return False
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--series", required=True)
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args(argv)
    from studio.config import load_config

    options = load_config(strict=False).stages["visuals"].options
    style = series_style(options, args.series)
    texts: list[str] = []
    for path in args.files:
        texts += [t for t in wanted_prompts(load(path), style, _keyed()) if t not in texts]
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=ai_workers()) as pool:
        got = sum(pool.map(_fetch, texts))
    print(f"prefetch: {got}/{len(texts)} new stills in {time.perf_counter() - started:.0f} s ({'parallel' if _keyed() else 'one per 45 s'})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
