#!/usr/bin/env python3
"""Post one video on instagram.com with Playwright, in a headless Chrome.

    python scripts/post_instagram_web.py VIDEO --caption-file TXT                  # stops before Share
    python scripts/post_instagram_web.py VIDEO --caption-file TXT --yes            # shares it, once
    ... --cover IMG  or  --cover-at SECONDS                                       # choose the cover
    ... --show                                                                    # visible window

Sign in once with --show: you type the password in that window, the script never does. The sign-in is kept
in %LOCALAPPDATA%\\ExplainIt\\instagram-web. The headless browser is not disguised: if Instagram asks for a
check, the script stops and you finish it with --show. Instagram's terms restrict automated tools, so post
one video at a time, never in bulk. tests/test_post_instagram_web.py rehearses this on a fake site.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Locator, Page, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from studio.config import load_config  # noqa: E402
from studio.pipeline import FatalStageError  # noqa: E402
from studio.publish.gates import assert_cap  # noqa: E402
from studio.publish.graph import GraphClient, IgError  # noqa: E402
from studio.publish.limits import load_publish, zone  # noqa: E402
from studio.publish.queue import record_post  # noqa: E402

PROFILE = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "ExplainIt" / "instagram-web"
SITE = "https://www.instagram.com"
LOGIN_WAIT_S, SHARE_WAIT_S, ACCOUNT_WAIT_MS = 1500, 1200, 120_000
SHAPE_TOLERANCE = 0.08
PACE = 1.0  # multiplies the settling pauses; the rehearsal test turns it down


class Stop(Exception):
    """A step did not look right; nothing further is clicked."""


def _say(message: str) -> None:
    print(message, flush=True)


def _pause(page: Page, ms: int) -> None:
    page.wait_for_timeout(int(ms * PACE))


def _prepare(context) -> None:
    """Hook for the rehearsal test, which answers for instagram.com itself."""


def _shape(video: Path) -> float:
    done = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                           "stream=width,height", "-of", "csv=p=0:s=x", str(video)],
                          capture_output=True, text=True, timeout=60, check=True)
    width, height = done.stdout.strip().split("x")[:2]
    return int(width) / int(height)


def _frame(video: Path, seconds: float, target: Path) -> Path:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(seconds), "-i", str(video),
                    "-frames:v", "1", "-q:v", "2", str(target)], check=True, timeout=300)
    return target


def _signed_in(page: Page) -> bool:
    return any(c["name"] == "sessionid" for c in page.context.cookies(SITE))


def _sign_in(page: Page, show: bool) -> None:
    if _signed_in(page):
        return
    if not show:
        raise Stop("not signed in to Instagram: run once with --show and sign in")
    _say("WAITING: sign in to Instagram in the Chrome window.")
    deadline = time.monotonic() + LOGIN_WAIT_S
    while not _signed_in(page):
        if time.monotonic() > deadline:
            raise Stop("no sign-in in time")
        page.wait_for_timeout(2000)
    _pause(page, 8000)  # let any follow-up check or prompt appear


def _check_account(page: Page, account: str) -> None:
    page.goto(f"{SITE}/accounts/edit/", wait_until="domcontentloaded")
    try:
        page.get_by_text(account, exact=True).first.wait_for(timeout=ACCOUNT_WAIT_MS)
    except PlaywrightError:
        raise Stop(f"cannot see @{account} signed in; run with --show to check the account") from None


def _click_if_shown(target: Locator) -> bool:
    if target.count() and target.first.is_visible():
        target.first.click()
        return True
    return False


def _open_composer(page: Page, video: Path) -> None:
    page.goto(f"{SITE}/", wait_until="domcontentloaded")
    _pause(page, 5000)
    for name in ("Not now", "Not Now"):
        _click_if_shown(page.get_by_role("button", name=name, exact=True))
    page.locator('svg[aria-label="New post"]').first.click()
    _pause(page, 1500)
    _click_if_shown(page.locator('svg[aria-label="Post"]'))
    chooser = page.locator('div[role="dialog"] input[type="file"]')
    chooser.first.wait_for(state="attached", timeout=30_000)
    chooser.first.set_input_files(str(video))
    _pause(page, 6000)
    _click_if_shown(page.get_by_role("button", name="OK", exact=True))


def _keep_shape(page: Page, shape: float) -> None:
    page.locator('svg[aria-label="Select crop"]').first.click(timeout=60_000)
    page.get_by_text("Original", exact=True).first.click()
    _pause(page, 2500)
    box = page.locator('div[role="dialog"] video').first.bounding_box()
    if not box or abs(box["width"] / box["height"] / shape - 1) > SHAPE_TOLERANCE:
        raise Stop("the preview is cropped, not the video's own shape")


def _next(page: Page) -> None:
    page.get_by_role("button", name="Next", exact=True).first.click(timeout=60_000)
    _pause(page, 3000)


def _set_cover(page: Page, cover: Path) -> None:
    chooser = page.locator('div[role="dialog"] input[type="file"][accept*="image"]')
    chooser.first.wait_for(state="attached", timeout=60_000)
    chooser.first.set_input_files(str(cover))
    _pause(page, 3000)


def _write_caption(page: Page, caption: str) -> None:
    box = page.locator('div[role="dialog"] div[contenteditable="true"]').first
    box.click(timeout=60_000)
    page.keyboard.insert_text(caption)
    _pause(page, 2000)
    if "".join(box.inner_text().split()) != "".join(caption.split()):
        raise Stop("the caption in the box does not match the file")


def _switch(page: Page, label: str) -> Locator | None:
    text = page.get_by_text(label, exact=False)
    if not text.count():
        return None
    row = text.first.locator("xpath=ancestor::div[.//input[@type='checkbox']][1]//input[@type='checkbox']")
    return row.first if row.count() else None


def _set_switch(page: Page, label: str, on: bool) -> bool:
    """Put one of the composer's switches where it belongs. False if it is not there or did not move."""
    switch = _switch(page, label)
    if switch is None:
        return False
    if switch.is_checked() != on:
        switch.click(force=True)
        _pause(page, 1500)
    return switch.is_checked() == on


def _options(page: Page, ai: bool) -> None:
    _click_if_shown(page.get_by_text("Advanced settings", exact=True))
    _pause(page, 1500)
    if ai and not _set_switch(page, "AI label", True):
        raise Stop("could not turn on the AI label this caption needs")
    if _switch(page, "Facebook ·") is not None and not _set_switch(page, "Facebook ·", False):
        raise Stop("could not turn off sharing to Facebook")


def _share(page: Page, record: Path, digest: str) -> None:
    record.write_text(json.dumps({"status": "unconfirmed", "video_hash": digest}), encoding="utf-8")
    page.get_by_role("button", name="Share", exact=True).first.click()
    page.get_by_text("has been shared", exact=False).first.wait_for(timeout=SHARE_WAIT_S * 1000)
    record.write_text(json.dumps({"status": "published", "video_hash": digest}), encoding="utf-8")


def _permalink(cfg, limits: dict, caption: str) -> str:
    """The new Reel's link, read through the API when it is connected. Empty if it cannot be told."""
    try:
        client = GraphClient(limits, cfg.home / ".env")
        host, version = client._host()
        url = f"{host}/{version}/{client.ig_user}/media?fields=caption,permalink&limit=3"
        for item in client._request("GET", url, None).get("data") or []:
            if "".join(str(item.get("caption") or "").split()) == "".join(caption.split()):
                return str(item.get("permalink") or "")
    except (FatalStageError, IgError, OSError):
        pass
    return ""


def _post(page: Page, args, caption: str, ai: bool, cover: Path | None, work: Path) -> None:
    page.goto(f"{SITE}/", wait_until="domcontentloaded")
    _sign_in(page, args.show)
    _check_account(page, args.account)
    _say(f"signed in as @{args.account}; opening the composer")
    video = args.video.resolve()
    _open_composer(page, video)
    _keep_shape(page, _shape(video))
    _next(page)
    if cover:
        _set_cover(page, cover)
    _next(page)
    _write_caption(page, caption)
    _options(page, ai)
    page.screenshot(path=str(work / "before_share.png"))


def _arguments(argv: list[str]):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("video", type=Path)
    parser.add_argument("--caption-file", type=Path, required=True)
    parser.add_argument("--cover", type=Path)
    parser.add_argument("--cover-at", type=float, metavar="SECONDS")
    parser.add_argument("--account")
    parser.add_argument("--show", action="store_true", help="visible window, needed to sign in")
    parser.add_argument("--yes", action="store_true", help="you have approved this video, account and caption")
    args = parser.parse_args(argv)
    given = [args.video, args.caption_file] + ([args.cover] if args.cover else [])
    if not all(p.is_file() for p in given):
        parser.error("give files that exist")
    return args


def run(argv: list[str]) -> int:
    args = _arguments(argv)
    cfg = load_config(ROOT / "configs")
    limits = load_publish(cfg)
    args.account = args.account or str(limits.get("account"))
    caption = args.caption_file.read_text(encoding="utf-8-sig").strip()
    ai = bool(limits.get("ai_label")) and "AI-generated" in caption
    work = args.video.resolve().parent / f"{args.video.stem}.post"
    work.mkdir(exist_ok=True)
    record = work / "instagram_web.json"
    digest = hashlib.sha256(args.video.read_bytes()).hexdigest()
    job = SimpleNamespace(dir=work, id=f"file-{digest[:16]}")
    if args.yes:
        if record.is_file() and json.loads(record.read_text(encoding="utf-8")).get("video_hash") == digest:
            _say("already tried to share this video: check the account before posting again")
            return 1
        try:
            assert_cap(cfg, job)
        except FatalStageError as error:
            _say(str(error))
            return 1
    cover = args.cover.resolve() if args.cover else None
    if args.cover_at is not None:
        cover = _frame(args.video.resolve(), args.cover_at, work / "cover.jpg")
    PROFILE.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as play:
        context = play.chromium.launch_persistent_context(
            str(PROFILE), channel="chrome", headless=not args.show, locale="en-US",
            viewport={"width": 1280, "height": 860})
        _prepare(context)
        page = context.pages[0] if context.pages else context.new_page()
        try:
            _post(page, args, caption, ai, cover, work)
            if not args.yes:
                _say(f"stopped before Share (see {work / 'before_share.png'}); add --yes to post")
                return 0
            _share(page, record, digest)
            page.screenshot(path=str(work / "after_share.png"))
        except (Stop, PlaywrightError) as error:
            page.screenshot(path=str(work / "stopped.png"))
            _say(f"STOPPED: {str(error).splitlines()[0]} (screenshot: {work / 'stopped.png'})")
            return 1
        finally:
            context.close()
    day = dt.datetime.now(zone(str(limits.get("timezone") or "UTC"))).date().isoformat()
    record_post(cfg.path("db"), job.id, day, dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"))
    _say(f"SHARED to @{args.account} {_permalink(cfg, limits, caption)}".rstrip())
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(run(sys.argv[1:]))
