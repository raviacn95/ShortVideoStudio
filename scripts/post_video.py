#!/usr/bin/env python3
"""Post one finished video file to Instagram and the linked Facebook Page, straight from this PC.

    python scripts/post_video.py VIDEO --caption-file TXT          # shows what would be posted
    python scripts/post_video.py VIDEO --caption-file TXT --yes    # posts it, once

Needs `python -m studio publish connect` done once. Pipeline jobs use `studio publish` instead.
"""
from __future__ import annotations

import argparse
import datetime as dt
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from studio.config import load_config  # noqa: E402
from studio.pipeline import FatalStageError  # noqa: E402
from studio.publish.facebook import awaiting_page, page_id, post_to_page, wants_page  # noqa: E402
from studio.publish.gates import assert_cap  # noqa: E402
from studio.publish.graph import GraphClient, IgError  # noqa: E402
from studio.publish.limits import load_publish, zone  # noqa: E402
from studio.publish.queue import record_post  # noqa: E402
from studio.publish.run import _publish_once, _read, _write  # noqa: E402
from studio.qa.approve import video_hash  # noqa: E402

PAGE_REEL_MAX_S = 90


def _seconds(video: Path) -> float:
    """Length of the video, or 0 when ffprobe cannot tell."""
    try:
        done = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                               str(video)], capture_output=True, text=True, timeout=60)
        return float(done.stdout.strip())
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return 0.0


def _instagram(cfg, limits: dict, client: GraphClient, job, caption: str) -> None:
    assert_cap(cfg, job)
    video = job.dir / "final.mp4"
    container = client.create_reel(video, video, caption)
    status = client.poll(container)
    if status != "FINISHED":
        raise FatalStageError(f"Instagram did not accept the video: {status}")
    media_id = _publish_once(client, container)
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    _write(job, {"status": "published", "media_id": media_id, "published_at": now,
                 "video_hash": video_hash(video), "permalink": None})
    day = dt.datetime.now(zone(str(limits.get("timezone") or "UTC"))).date().isoformat()
    record_post(cfg.path("db"), job.id, day, now)
    _write(job, {**_read(job), "permalink": client.permalink(media_id)})


def _post(cfg, limits: dict, video: Path, caption: str) -> str:
    client = GraphClient(limits, cfg.home / ".env")
    page = wants_page(limits)
    if page:
        page_id()
    work = video.parent / f"{video.stem}.post"
    work.mkdir(exist_ok=True)
    job = SimpleNamespace(dir=work, id=f"file-{video_hash(video)[:16]}")
    record = _read(job)
    same = record.get("video_hash") == video_hash(video)
    if record.get("status") == "published" and same and not (page and awaiting_page(job)):
        raise FatalStageError(f"already posted: {record.get('permalink')}")
    shutil.copyfile(video, work / "final.mp4")
    (work / "caption.txt").write_text(caption, encoding="utf-8")
    if not (record.get("status") == "published" and same):
        _instagram(cfg, limits, client, job, caption)
    if page:
        post_to_page(job, limits, client)
    return str(_read(job).get("permalink") or "")


def run(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("video", type=Path)
    parser.add_argument("--caption-file", type=Path, required=True)
    parser.add_argument("--cover-at", type=float, metavar="SECONDS", help="use the frame at this time as the cover")
    parser.add_argument("--yes", action="store_true", help="you have approved this video, account and caption")
    args = parser.parse_args(argv)
    if not (args.video.is_file() and args.caption_file.is_file()):
        parser.error("give an existing video and caption file")

    cfg = load_config(ROOT / "configs")
    limits = load_publish(cfg)
    if args.cover_at is not None:
        limits = {**limits, "thumb_offset_ms": int(args.cover_at * 1000)}
    if wants_page(limits) and _seconds(args.video) > PAGE_REEL_MAX_S:
        limits = {**limits, "facebook_page": False}
        print(f"Skipping the Facebook Page: its Reels take {PAGE_REEL_MAX_S} seconds at most.")
    caption = args.caption_file.read_text(encoding="utf-8-sig").strip()
    where = f"Instagram @{limits.get('account')}" + (" and its Facebook Page" if wants_page(limits) else "")
    if not args.yes:
        print(f"Would post {args.video} to {where} with this caption:\n\n{caption}\n\nNothing sent; add --yes to post.")
        return 0
    try:
        link = _post(cfg, limits, args.video.resolve(), caption)
    except (FatalStageError, IgError) as error:
        print(error, file=sys.stderr)
        return 1
    print(f"posted to {where}: {link}")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(run(sys.argv[1:]))
