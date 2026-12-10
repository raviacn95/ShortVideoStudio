#!/usr/bin/env python3
"""Send a finished video to Instagram through your own Postiz. Saves a draft unless told to publish.

    python scripts/postiz_post.py --check
    python scripts/postiz_post.py VIDEO --caption-file TXT --account NAME            # draft only
    python scripts/postiz_post.py VIDEO --caption-file TXT --account NAME --now --yes

Needs POSTIZ_API_KEY (Postiz: Settings, Developers) and POSTIZ_URL in .env.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Mapping

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from studio.pipeline import FatalStageError  # noqa: E402
from studio.publish.postiz import LOCAL, Postiz, Send, http, multipart, require_public  # noqa: E402


def read_env() -> dict[str, str]:
    values = dict(os.environ)
    path = ROOT / ".env"
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            key, found, value = line.partition("=")
            if found and not key.startswith("#"):
                values.setdefault(key.strip(), value.strip().strip('"'))
    return values


def run(argv: list[str], *, env: Mapping[str, str] | None = None, send: Send = http) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("video", type=Path, nargs="?")
    parser.add_argument("--caption-file", type=Path)
    parser.add_argument("--account", help="Instagram account name as connected in Postiz")
    parser.add_argument("--check", action="store_true", help="only list the connected accounts")
    parser.add_argument("--now", action="store_true", help="publish immediately instead of saving a draft")
    parser.add_argument("--yes", action="store_true", help="confirms you approved publishing with --now")
    args = parser.parse_args(argv)

    env = read_env() if env is None else env
    url = (env.get("POSTIZ_URL") or LOCAL).rstrip("/")
    key = env.get("POSTIZ_API_KEY")
    if not key:
        raise SystemExit("POSTIZ_API_KEY is not set: create it in Postiz (Settings, Developers) and add it to .env")
    if args.now and not args.yes:
        raise SystemExit("publishing is public: add --yes once you have approved the video, account and caption")
    try:
        _send_video(args, parser, Postiz(url, key, send))
    except FatalStageError as error:
        raise SystemExit(str(error)) from None


def _send_video(args: argparse.Namespace, parser: argparse.ArgumentParser, client: Postiz) -> None:
    if args.now:
        require_public(client.url)
    if args.check:
        names = ", ".join(c["name"] for c in client.channels()) or "none"
        print(f"Instagram accounts connected in Postiz: {names}")
        return
    if not (args.video and args.video.is_file() and args.caption_file and args.account):
        parser.error("give an existing video, --caption-file and --account")
    caption = args.caption_file.read_text(encoding="utf-8-sig").strip()
    client.post("now" if args.now else "draft", args.account, args.video, caption)
    print(f"sent to Postiz for {args.account}: check {client.url} that it was published" if args.now else
          f"draft saved for {args.account}: open {client.url} to check it and publish")


if __name__ == "__main__":
    run(sys.argv[1:])
