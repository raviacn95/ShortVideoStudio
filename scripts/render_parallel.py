"""Render a browser-canvas film's frames in parallel (free: just more Chromium workers on idle cores).

    python scripts/render_parallel.py runs/japan [--workers N] [--fps 30] [--out frames] [--frames A-B]

The run folder must hold `render.py START END OUTDIR` (writes OUTDIR/%05d.jpg) and `timeline.json` with a
`total` in seconds, like runs/explainer and runs/japan. The frame range is cut into small chunks that a pool of
workers pulls from, so a slow scene never leaves the other cores idle; missing frames are re-rendered at the end.
Default workers: logical cores - 4, between 2 and 12 (Chromium's software canvas stops scaling past ~12).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def default_workers() -> int:
    return max(2, min(12, (os.cpu_count() or 8) - 4))


def render_chunk(run: Path, a: int, b: int, out: str) -> int:
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    proc = subprocess.run([sys.executable, "render.py", str(a), str(b), out], cwd=run, env=env, capture_output=True, text=True)
    if proc.returncode or "PAGE ERROR" in proc.stdout:
        print(f"chunk {a}-{b} problem:\n{(proc.stdout + proc.stderr)[-600:]}", file=sys.stderr)
    return proc.returncode


def render_missing(run: Path, wanted: range, out: str, workers: int, t0: float) -> int:
    todo = [i for i in wanted if not (run / out / f"{i:05d}.jpg").is_file()]
    size = max(1, min(200, math.ceil(len(todo) / (workers * 3))))
    lists = [",".join(map(str, todo[a:a + size])) + "," for a in range(0, len(todo), size)]
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for proc in pool.map(lambda frames: subprocess.run([sys.executable, "render.py", frames, out], cwd=run, env=env,
                                                          capture_output=True, text=True), lists):
            if proc.returncode or "PAGE ERROR" in proc.stdout:
                print((proc.stdout + proc.stderr)[-600:], file=sys.stderr)
    missing = sum(1 for i in todo if not (run / out / f"{i:05d}.jpg").is_file())
    print(f"{len(todo) - missing} drawn, {len(wanted) - len(todo)} reused, {missing} missing in {time.time() - t0:.0f}s")
    return 1 if missing else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    ap.add_argument("--workers", type=int, default=default_workers())
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--out", default="frames")
    ap.add_argument("--frames", help="A-B (end exclusive); default the whole timeline")
    ap.add_argument("--skip-existing", action="store_true", help="draw only frames not already in --out "
                    "(render.py must accept a comma list)")
    args = ap.parse_args()
    run = args.run.resolve()
    if args.frames:
        lo, hi = (int(x) for x in args.frames.split("-"))
    else:
        total = json.loads((run / "timeline.json").read_text(encoding="utf-8"))["total"]
        lo, hi = 0, int(total * args.fps) + 1
    n = hi - lo
    size = max(40, math.ceil(n / (args.workers * 3)))
    chunks = [(a, min(hi, a + size)) for a in range(lo, hi, size)]
    out = run / args.out
    out.mkdir(exist_ok=True)
    t0 = time.time()
    if args.skip_existing:
        return render_missing(run, range(lo, hi), args.out, args.workers, t0)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        codes = list(pool.map(lambda c: render_chunk(run, c[0], c[1], args.out), chunks))
    missing = [i for i in range(lo, hi) if not (out / f"{i:05d}.jpg").is_file()]
    if missing:
        print(f"{len(missing)} frames missing after the pool; re-rendering them in one worker", file=sys.stderr)
        for a in range(missing[0], missing[-1] + 1, size):
            render_chunk(run, a, min(missing[-1] + 1, a + size), args.out)
        missing = [i for i in range(lo, hi) if not (out / f"{i:05d}.jpg").is_file()]
    dt = time.time() - t0
    print(f"{n - len(missing)}/{n} frames in {dt:.0f}s with {args.workers} workers = {n / dt:.1f} fps; failed chunks: {sum(1 for c in codes if c)}")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
