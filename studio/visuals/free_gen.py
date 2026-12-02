"""Fan out free stills.

Pollinations free tier is one image every 45 seconds per IP, so extra threads
on that one host only collect HTTP 402. Docker Desktop is installed here, but
there is no NVIDIA GPU, so a local Flux container is not started.
shortcut: set POLLINATIONS_KEYS=key1,key2 to run one worker per pollen key.
"""
from __future__ import annotations

import os
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

from studio.learner import record

Fetch = Callable[[str, Path], tuple[int, int]]


def docker_can_draw() -> bool:
    return shutil.which("nvidia-smi") is not None


def workers() -> int:
    keys = [item.strip() for item in os.environ.get("POLLINATIONS_KEYS", "").split(",") if item.strip()]
    if not docker_can_draw():
        return max(1, len(keys))
    return max(1, len(keys))


def fetch_all(pairs: list[tuple[str, Path]], fetch: Fetch) -> list[tuple[int, int]]:
    count = workers()
    record("free_gen", {"docker_gpu": docker_can_draw(), "workers": count, "limit": "pollinations 1 per 45s per IP"})
    if count == 1:
        return [fetch(prompt, dest) for prompt, dest in pairs]
    with ThreadPoolExecutor(count) as pool:
        return list(pool.map(lambda item: fetch(item[0], item[1]), pairs))
