"""Direct YouTube upload with the YouTube Data API v3, from this PC to Google. Standard library only.

One-time setup: a Google Cloud project with the YouTube Data API v3 on and an OAuth client of type
"Desktop app". `connect` signs you in through the browser and keeps the refresh token in .env.
"""
from __future__ import annotations

import base64
import hashlib
import http.server
import json
import os
import secrets as random_secrets
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path
from typing import Any, Callable

from studio.pipeline import FatalStageError
from studio.publish.redact import redact, track
from studio.publish.tokens import load_env_file, write_env

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3"
UPLOAD = "https://www.googleapis.com/upload/youtube/v3"
SCOPES = ("https://www.googleapis.com/auth/youtube.upload "
          "https://www.googleapis.com/auth/youtube.readonly")
PRIVACY = ("public", "unlisted", "private")
TITLE_LIMIT, DESCRIPTION_LIMIT_BYTES, THUMBNAIL_LIMIT_BYTES = 100, 5000, 2 * 1024 * 1024
EDUCATION_CATEGORY = "27"


def _open(request: urllib.request.Request, timeout: int = 120) -> tuple[dict[str, Any], Any]:
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
            return (json.loads(raw) if raw else {}), response.headers
    except urllib.error.HTTPError as error:
        detail = redact(error.read().decode("utf-8", "replace"))[:400]
        raise FatalStageError(f"Google refused ({error.code}): {detail}") from None
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        raise FatalStageError(f"cannot reach Google: {redact(str(error))}") from None


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise FatalStageError(f"YouTube is not connected ({name} is empty): run "
                              "python scripts/post_youtube.py --connect <client_secret.json>")
    return value


def _token_call(fields: dict[str, str]) -> dict[str, Any]:
    request = urllib.request.Request(TOKEN_URL, data=urllib.parse.urlencode(fields).encode(), method="POST")
    request.add_header("Content-Type", "application/x-www-form-urlencoded")
    payload, _ = _open(request)
    for key in ("access_token", "refresh_token"):
        track(str(payload.get(key) or ""))
    return payload


def access_token(env_path: Path) -> str:
    load_env_file(env_path)
    secret, refresh = _required("YOUTUBE_CLIENT_SECRET"), _required("YOUTUBE_REFRESH_TOKEN")
    track(secret)
    track(refresh)
    return str(_token_call({"client_id": _required("YOUTUBE_CLIENT_ID"), "client_secret": secret,
                            "refresh_token": refresh, "grant_type": "refresh_token"})["access_token"])


class _Redirect(http.server.BaseHTTPRequestHandler):
    result: dict[str, list[str]] = {}

    def do_GET(self) -> None:  # noqa: N802 (name fixed by http.server)
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
        if "code" in query or "error" in query:
            type(self).result = query
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"Done. You can close this tab and go back to the terminal.")
        except OSError:
            pass  # the browser closed the tab early; the code has already arrived

    def log_message(self, *args: Any) -> None:
        return  # the request line holds the sign-in code


def wait_for_code(auth_url_for: Callable[[str, str], str], timeout_s: int = 300) -> tuple[str, str]:
    """Open Google's sign-in page and wait for it to send the code back to this PC."""
    _Redirect.result = {}
    state = random_secrets.token_urlsafe(16)
    with http.server.HTTPServer(("127.0.0.1", 0), _Redirect) as server:
        redirect = f"http://127.0.0.1:{server.server_port}"
        url = auth_url_for(redirect, state)
        print(f"Opening your browser. If it does not open, paste this address into it:\n{url}\n")
        webbrowser.open(url)
        deadline = time.monotonic() + timeout_s
        while not _Redirect.result and time.monotonic() < deadline:
            server.timeout = max(1.0, deadline - time.monotonic())
            server.handle_request()  # also answers stray requests such as the tab icon
    result = _Redirect.result
    if result.get("state") != [state] or "code" not in result:
        reason = (result.get("error") or ["no answer in time"])[0]
        raise FatalStageError(f"sign-in did not finish: {reason}. Run --connect again.")
    return result["code"][0], redirect


def _read_client(path: Path) -> tuple[str, str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        client = data.get("installed") or data["web"]
        return str(client["client_id"]), str(client["client_secret"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise FatalStageError("that file is not a Google OAuth client file (type Desktop app)") from None


def _env_client(env_path: Path) -> tuple[str, str]:
    load_env_file(env_path)
    client_id = os.environ.get("YOUTUBE_CLIENT_ID", "").strip()
    client_secret = os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip()
    if not (client_id and client_secret):
        raise FatalStageError("put YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET in .env, "
                              "or give the client JSON file after --connect")
    return client_id, client_secret


def connect(client_file: Path | None, env_path: Path) -> str:
    """Sign in once, save what is needed for later uploads and return the channel name."""
    client_id, client_secret = _read_client(client_file) if client_file else _env_client(env_path)
    track(client_secret)
    verifier = random_secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()

    def auth_url_for(redirect: str, state: str) -> str:
        return AUTH_URL + "?" + urllib.parse.urlencode({
            "client_id": client_id, "redirect_uri": redirect, "response_type": "code", "scope": SCOPES,
            "access_type": "offline", "prompt": "consent", "state": state,
            "code_challenge": challenge, "code_challenge_method": "S256"})

    code, redirect = wait_for_code(auth_url_for)
    tokens = _token_call({"client_id": client_id, "client_secret": client_secret, "code": code,
                          "code_verifier": verifier, "redirect_uri": redirect,
                          "grant_type": "authorization_code"})
    if not tokens.get("refresh_token"):
        raise FatalStageError("Google sent no refresh token; run --connect again and allow every box")
    channel_id, title = _channel(str(tokens["access_token"]))
    write_env(env_path, {"YOUTUBE_CLIENT_ID": client_id, "YOUTUBE_CLIENT_SECRET": client_secret,
                         "YOUTUBE_REFRESH_TOKEN": str(tokens["refresh_token"]),
                         "YOUTUBE_CHANNEL_ID": channel_id, "YOUTUBE_CHANNEL_TITLE": title})
    return title


def _channel(token: str) -> tuple[str, str]:
    request = urllib.request.Request(f"{API}/channels?part=snippet&mine=true", method="GET")
    request.add_header("Authorization", "Bearer " + token)
    items = _open(request)[0].get("items") or []
    if not items:
        raise FatalStageError("that Google account has no YouTube channel")
    return str(items[0]["id"]), str(items[0]["snippet"]["title"]).replace("\n", " ")


def check_text(title: str, description: str) -> None:
    if not title or len(title) > TITLE_LIMIT:
        raise FatalStageError(f"the title must be 1 to {TITLE_LIMIT} characters, this one is {len(title)}")
    size = len(description.encode("utf-8"))
    if size > DESCRIPTION_LIMIT_BYTES:
        raise FatalStageError(f"the description is {size} bytes, YouTube allows {DESCRIPTION_LIMIT_BYTES}")
    if set("<>") & set(title + description):
        raise FatalStageError("YouTube does not allow < or > in the title or description")


def start_upload(token: str, video: Path, title: str, description: str, privacy: str, ai: bool) -> str:
    """Create the upload session. Nothing is on the channel until the file itself is sent."""
    body = {"snippet": {"title": title, "description": description, "categoryId": EDUCATION_CATEGORY},
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False,
                       "containsSyntheticMedia": ai}}
    request = urllib.request.Request(f"{UPLOAD}/videos?uploadType=resumable&part=snippet,status",
                                     data=json.dumps(body).encode("utf-8"), method="POST")
    request.add_header("Authorization", "Bearer " + token)
    request.add_header("Content-Type", "application/json; charset=UTF-8")
    request.add_header("X-Upload-Content-Type", "video/mp4")
    request.add_header("X-Upload-Content-Length", str(video.stat().st_size))
    location = str(_open(request)[1].get("Location") or "")
    parts = urllib.parse.urlsplit(location)
    if parts.scheme != "https" or not str(parts.hostname).endswith(".googleapis.com"):
        raise FatalStageError("Google returned an unexpected upload address")
    track(location)
    return location


def send_file(token: str, session: str, video: Path) -> tuple[str, str]:
    """Send the video and return its id and the privacy YouTube actually gave it."""
    with video.open("rb") as handle:
        request = urllib.request.Request(session, data=handle, method="PUT")
        request.add_header("Authorization", "Bearer " + token)
        request.add_header("Content-Type", "video/mp4")
        request.add_header("Content-Length", str(video.stat().st_size))
        payload = _open(request, timeout=900)[0]
    if not payload.get("id"):
        raise FatalStageError("YouTube returned no video id")
    return str(payload["id"]), str((payload.get("status") or {}).get("privacyStatus") or "")


def set_thumbnail(token: str, video_id: str, image: Path) -> None:
    data = image.read_bytes()
    if len(data) > THUMBNAIL_LIMIT_BYTES:
        raise FatalStageError("the thumbnail is over 2 MB")
    kind = "image/png" if image.suffix.lower() == ".png" else "image/jpeg"
    request = urllib.request.Request(f"{UPLOAD}/thumbnails/set?videoId={urllib.parse.quote(video_id)}",
                                     data=data, method="POST")
    request.add_header("Authorization", "Bearer " + token)
    request.add_header("Content-Type", kind)
    _open(request)
