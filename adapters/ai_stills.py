"""Free AI stills from the fastest free source that is set up, in order:

1. Cloudflare Workers AI (FLUX schnell, free daily allocation, parallel)
2. Pollinations with the user's key (free Quest credit, 5 at a time)
3. Pollinations anonymous (free, one image per 45 s)

A source that fails or runs out hands the still to the next one, so a run never stops for images.
"""
from __future__ import annotations

import logging
from pathlib import Path

from adapters import cloudflare_ai, pollinations

log = logging.getLogger("studio.visuals")

SOURCES = {
    "cloudflare": ("cloudflare-flux", "https://developers.cloudflare.com/workers-ai/"),
    "pollinations": ("pollinations-flux", "https://pollinations.ai"),
}


def fast() -> bool:
    """True when stills can be fetched in parallel (a free daily quota or a key is set up)."""
    return cloudflare_ai.available() or bool(pollinations.api_key())


def fetch(prompt: str, seed: int, dest: Path, attempts: int = 3) -> str:
    """Write one still to dest (plus a .src note of where it came from); returns that source key."""
    used = "pollinations"
    if cloudflare_ai.available():
        try:
            cloudflare_ai.fetch_still(prompt, dest)
            used = "cloudflare"
        except Exception as exc:  # noqa: BLE001 - quota spent or service down: the next free source takes it
            log.warning("cloudflare still failed, falling back to pollinations: %s", exc)
    if used == "pollinations":
        pollinations.fetch_still(prompt, seed, dest, attempts=attempts)
    Path(str(dest) + ".src").write_text(used, encoding="utf-8")
    return used


def source_of(still: Path) -> str:
    """Where a cached still came from; stills cached before the .src notes are Pollinations."""
    note = Path(str(still) + ".src")
    used = note.read_text(encoding="utf-8").strip() if note.is_file() else ""
    return used if used in SOURCES else "pollinations"
