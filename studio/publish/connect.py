"""One-time Instagram connection for the direct route, replacing a server's "connect account" screen.

Put FACEBOOK_APP_ID, FACEBOOK_APP_SECRET and a short-lived FACEBOOK_USER_TOKEN in .env, then run
`publish connect`. It saves the long-lived Page token (which has no expiry date) and the Instagram user id.
"""
from __future__ import annotations

import getpass
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from studio.config import Config
from studio.pipeline import FatalStageError
from studio.publish.limits import load_publish
from studio.publish.redact import redact, track
from studio.publish.tokens import load_env_file, write_env


def _get(url: str, params: dict[str, str]) -> dict[str, Any]:
    request = urllib.request.Request(f"{url}?{urllib.parse.urlencode(params)}", method="GET")
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = redact(error.read().decode("utf-8", "replace"))[:300]
        raise FatalStageError(f"Meta refused ({error.code}): {detail}") from None
    except urllib.error.URLError as error:
        raise FatalStageError(f"cannot reach Meta: {error.reason}") from None


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise FatalStageError(f"connect: set {name} in .env first")
    track(value)
    return value


def _interactive() -> bool:
    return bool(sys.stdin and sys.stdin.isatty())


def _user_token() -> str:
    if not os.environ.get("FACEBOOK_USER_TOKEN", "").strip() and _interactive():
        pasted = getpass.getpass("Paste the Graph API Explorer token (it stays hidden), then press Enter: ")
        os.environ["FACEBOOK_USER_TOKEN"] = pasted.strip()
    return _required("FACEBOOK_USER_TOKEN")


def _check_permissions(graph: str, token: str, limits: dict, env_path: Path) -> None:
    needed = ["instagram_basic", "instagram_content_publish", "pages_show_list", "pages_read_engagement"]
    if limits.get("facebook_page"):
        needed.append("pages_manage_posts")
    found = _get(f"{graph}/me/permissions", {"access_token": token}).get("data") or []
    missing = [p for p in needed
               if p not in {row.get("permission") for row in found if row.get("status") == "granted"}]
    if missing:
        write_env(env_path, {"FACEBOOK_USER_TOKEN": ""})
        raise FatalStageError(
            "connect: the token is missing these permissions: " + ", ".join(missing)
            + ". Add them in Graph API Explorer, generate a new token and run connect again.")


def _find_page(pages: list[dict], account: str) -> dict:
    linked = [p for p in pages if p.get("instagram_business_account")]
    for page in linked:
        if str(page["instagram_business_account"].get("username", "")).lower() == account.lstrip("@").lower():
            return page
    found = ", ".join(str(p["instagram_business_account"].get("username")) for p in linked) or "none"
    raise FatalStageError(
        f"connect: no Facebook Page is linked to Instagram account {account!r}; linked accounts: {found}")


def connect(cfg: Config) -> int:
    try:
        return _connect(cfg)
    except FatalStageError as error:
        print(redact(str(error)), file=sys.stderr)
        return 1


def _connect(cfg: Config) -> int:
    env_path = cfg.home / ".env"
    load_env_file(env_path)
    limits = load_publish(cfg)
    app_id, secret = _required("FACEBOOK_APP_ID"), _required("FACEBOOK_APP_SECRET")
    short = _user_token()
    account = str(limits.get("account") or "").strip()
    if not account:
        raise FatalStageError("connect: set account in configs/publish.yaml")
    graph = f"{limits['host_facebook']}/{limits['api_version_facebook']}"
    exchanged = _get(f"{graph}/oauth/access_token", {
        "grant_type": "fb_exchange_token", "client_id": app_id,
        "client_secret": secret, "fb_exchange_token": short})
    long_token = str(exchanged.get("access_token") or "")
    if not long_token:
        raise FatalStageError("connect: Meta returned no long-lived token")
    track(long_token)
    _check_permissions(graph, long_token, limits, env_path)
    pages = _get(f"{graph}/me/accounts", {
        "fields": "id,name,access_token,instagram_business_account{id,username}",
        "limit": "100", "access_token": long_token})
    page = _find_page(pages.get("data") or [], account)
    write_env(env_path, {
        "INSTAGRAM_ACCESS_TOKEN": str(page["access_token"]),
        "INSTAGRAM_IG_USER_ID": str(page["instagram_business_account"]["id"]),
        "INSTAGRAM_TOKEN_EXPIRES_AT": "",
        "FACEBOOK_PAGE_ID": str(page["id"]),
        "FACEBOOK_USER_TOKEN": "",
    })
    print(f"connected @{page['instagram_business_account']['username']} through the Page {page['name']!r}; "
          "saved to .env (FACEBOOK_USER_TOKEN cleared)")
    return 0
