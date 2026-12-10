#!/usr/bin/env python3
"""Upload one finished video to your YouTube channel, straight from this PC.

    python scripts/post_youtube.py --connect client_secret.json                       # sign in, once
    python scripts/post_youtube.py VIDEO --text-file TXT --privacy public             # shows the upload
    python scripts/post_youtube.py VIDEO --text-file TXT --privacy public --yes       # uploads it, once

The text file's first line is the title; the rest is the description.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from studio.config import load_config  # noqa: E402
from studio.pipeline import FatalStageError  # noqa: E402
from studio.publish import youtube  # noqa: E402
from studio.publish.redact import redact  # noqa: E402
from studio.publish.tokens import load_env_file  # noqa: E402
from studio.qa.approve import video_hash  # noqa: E402


def _read_text(path: Path) -> tuple[str, str]:
    title, _, description = path.read_text(encoding="utf-8-sig").strip().partition("\n")
    return title.strip(), description.strip()


def _upload(args: argparse.Namespace, env_path: Path, title: str, description: str) -> None:
    if not args.privacy:
        raise FatalStageError("choose who can watch: --privacy public, unlisted or private")
    work = args.video.parent / f"{args.video.stem}.post"
    record_path = work / "youtube.json"
    record = json.loads(record_path.read_text(encoding="utf-8")) if record_path.is_file() else {}
    digest = video_hash(args.video)
    if record.get("video_hash") == digest:
        if record.get("status") == "published":
            raise FatalStageError(f"already uploaded: {record.get('link')}")
        raise FatalStageError("an earlier upload was not confirmed: check your channel first, "
                              f"then delete {record_path} to try again")
    token = youtube.access_token(env_path)
    session = youtube.start_upload(token, args.video, title, description, args.privacy, args.ai)
    work.mkdir(exist_ok=True)
    record = {"status": "unconfirmed", "video_hash": digest}
    record_path.write_text(json.dumps(record), encoding="utf-8")
    try:
        video_id, privacy = youtube.send_file(token, session, args.video)
    except FatalStageError as error:
        raise FatalStageError(f"upload not confirmed, check your channel before trying again: {error}") from None
    link = f"https://youtu.be/{video_id}"
    record_path.write_text(json.dumps({**record, "status": "published", "link": link}), encoding="utf-8")
    print(f"uploaded: {link} ({privacy or args.privacy})")
    if args.thumbnail:
        try:
            youtube.set_thumbnail(token, video_id, args.thumbnail)
            print("thumbnail set")
        except FatalStageError as error:
            print(f"the video is up, but the thumbnail was not set: {error}")


def _arguments(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("video", type=Path, nargs="?")
    parser.add_argument("--connect", nargs="?", const="", metavar="CLIENT_JSON",
                        help="sign in once; without a file, the two client values in .env are used")
    parser.add_argument("--text-file", type=Path, help="first line title, rest description")
    parser.add_argument("--thumbnail", type=Path)
    parser.add_argument("--privacy", choices=youtube.PRIVACY)
    parser.add_argument("--ai", action="store_true", help="tell YouTube the content is altered or synthetic")
    parser.add_argument("--yes", action="store_true", help="you have approved this video, channel and text")
    args = parser.parse_args(argv)
    if args.connect is None:
        files = [args.video, args.text_file] + ([args.thumbnail] if args.thumbnail else [])
        if not all(path and path.is_file() for path in files):
            parser.error("give an existing video, --text-file and (if used) thumbnail")
    return args


def run(argv: list[str]) -> int:
    args = _arguments(argv)
    env_path = load_config(ROOT / "configs").home / ".env"
    try:
        if args.connect is not None:
            client_file = Path(args.connect) if args.connect else None
            print(f"connected to the YouTube channel: {youtube.connect(client_file, env_path)}")
            return 0
        title, description = _read_text(args.text_file)
        youtube.check_text(title, description)
        if not args.yes:
            load_env_file(env_path)
            channel = os.environ.get("YOUTUBE_CHANNEL_TITLE") or "(not connected yet)"
            print(f"Would upload {args.video} to the YouTube channel {channel} "
                  f"as {args.privacy or '(choose --privacy)'}:\n\n{title}\n\n{description}\n\n"
                  "Nothing sent; add --yes to upload.")
            return 0
        _upload(args, env_path, title, description)
    except (FatalStageError, OSError) as error:
        print(redact(str(error)), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(run(sys.argv[1:]))
