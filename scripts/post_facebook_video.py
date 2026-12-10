#!/usr/bin/env python3
"""Post one video of any length to the Facebook Page as a normal video (Page Reels stop at 90 seconds).

    python scripts/post_facebook_video.py VIDEO --caption-file TXT --title T          # preview
    python scripts/post_facebook_video.py VIDEO --caption-file TXT --title T --yes    # posts it, once

Needs `python -m studio publish connect` done once.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from studio.config import load_config  # noqa: E402
from studio.pipeline import FatalStageError  # noqa: E402
from studio.publish.facebook import page_id  # noqa: E402
from studio.publish.graph import GraphClient  # noqa: E402
from studio.publish.limits import load_publish  # noqa: E402
from studio.publish.redact import redact  # noqa: E402

VIDEO_HOST = "https://graph-video.facebook.com"
MAX_BYTES = 1_000_000_000


def _call(url: str, data: dict, files: dict | None = None) -> dict:
    reply = requests.post(url, data=data, files=files, timeout=600)
    try:
        body = reply.json()
    except ValueError:
        raise FatalStageError(f"Facebook sent no readable reply (HTTP {reply.status_code})") from None
    if not reply.ok:
        raise FatalStageError(f"Facebook refused: {redact(str(body.get('error', body)))[:300]}")
    return body


def upload(video: Path, caption: str, title: str, client: GraphClient, page: str, version: str, marker: Path) -> str:
    """Send the file in pieces; nothing is public until the final call, which is never repeated."""
    url = f"{VIDEO_HOST}/{version}/{page}/videos"
    token = {"access_token": client.token}
    begun = _call(url, {**token, "upload_phase": "start", "file_size": video.stat().st_size})
    session = begun["upload_session_id"]
    start, end = int(begun["start_offset"]), int(begun["end_offset"])
    with video.open("rb") as handle:
        while start < end:
            handle.seek(start)
            sent = _call(url, {**token, "upload_phase": "transfer", "upload_session_id": session,
                               "start_offset": start},
                         {"video_file_chunk": (video.name, handle.read(end - start), "application/octet-stream")})
            start, end = int(sent["start_offset"]), int(sent["end_offset"])
    marker.write_text(f"{begun['video_id']} sent, not confirmed", encoding="utf-8")
    done = _call(url, {**token, "upload_phase": "finish", "upload_session_id": session,
                       "title": title, "description": caption})
    if not done.get("success"):
        raise FatalStageError("Facebook did not confirm; check the Page before sending again")
    return str(begun["video_id"])


def run(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("video", type=Path)
    parser.add_argument("--caption-file", type=Path, required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--yes", action="store_true", help="you have approved this video, Page and text")
    args = parser.parse_args(argv)
    if not (args.video.is_file() and args.caption_file.is_file()):
        parser.error("give an existing video and caption file")
    if args.video.stat().st_size > MAX_BYTES:
        parser.error("the video is over 1 GB")
    marker = args.video.with_name(args.video.name + ".facebook-posted")
    if marker.exists():
        parser.error(f"already sent (see {marker.name}); check the Page")
    caption = args.caption_file.read_text(encoding="utf-8-sig").strip()
    if not args.yes:
        print(f"Would post {args.video} to the Facebook Page as '{args.title}':\n\n{caption}\n\nNothing sent.")
        return 0
    cfg = load_config(ROOT / "configs")
    limits = load_publish(cfg)
    try:
        client = GraphClient(limits, cfg.home / ".env")
        page = page_id()
        video_id = upload(args.video, caption, args.title, client, page, client._host()[1], marker)
    except FatalStageError as error:
        print(error, file=sys.stderr)
        return 1
    except (requests.RequestException, ValueError) as error:
        print(f"Not confirmed, check the Page before sending again: {redact(str(error))}", file=sys.stderr)
        return 1
    marker.write_text(video_id, encoding="utf-8")
    print(f"posted to the Facebook Page: https://www.facebook.com/watch/?v={video_id}")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(run(sys.argv[1:]))
