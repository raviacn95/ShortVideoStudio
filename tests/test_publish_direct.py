"""The direct route: the video file goes from this PC to Meta, with no server or public address."""
from __future__ import annotations

import io
import json
import urllib.parse
from pathlib import Path

import pytest

from studio.cli import main
from tests.test_stage8_publish import CONFIGS, _ready


class _Meta:
    """Stands in for graph.facebook.com and rupload.facebook.com."""

    granted = ["instagram_basic", "instagram_content_publish", "pages_show_list",
               "pages_read_engagement", "pages_manage_posts"]

    def __init__(self):
        self.requests: list = []

    def __call__(self, request, timeout=None):
        url = urllib.parse.urlsplit(request.full_url)
        self.requests.append(request)
        if url.path.endswith("/oauth/access_token"):
            answer = {"access_token": "LONG-USER-TOKEN", "expires_in": 5183944}
        elif url.path.endswith("/me/permissions"):
            answer = {"data": [{"permission": p, "status": "granted"} for p in self.granted]}
        elif url.path.endswith("/me/accounts"):
            answer = {"data": [
                {"name": "Other", "access_token": "OTHER-PAGE-TOKEN"},
                {"id": "777", "name": "Explain", "access_token": "PAGE-TOKEN-123",
                 "instagram_business_account": {"id": "178", "username": "explainit60"}}]}
        elif url.path.endswith("/video_reels"):
            answer = {"video_id": "v1", "upload_url": "https://rupload.facebook.com/video-upload/v26.0/v1",
                      "success": True}
        elif url.path.endswith("/v1"):
            answer = {"status": {"publishing_phase": {"publish_status": "published"}}}
        elif url.hostname == "rupload.facebook.com":
            answer = {"success": True}
        elif url.path.endswith("/media"):
            answer = {"id": "c1", "uri": "https://rupload.facebook.com/ig-api-upload/v26.0/c1"}
        elif url.path.endswith("/media_publish"):
            answer = {"id": "m1"}
        elif url.path.endswith("/m1"):
            answer = {"permalink": "https://www.instagram.com/reel/x/"}
        else:
            answer = {"status_code": "FINISHED"}
        return io.BytesIO(json.dumps(answer).encode("utf-8"))


@pytest.fixture
def meta(monkeypatch):
    fake = _Meta()
    monkeypatch.setattr("urllib.request.urlopen", fake)
    return fake


def _publish(tmp_path: Path, monkeypatch, *argv: str) -> int:
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    monkeypatch.delenv("STUDIO_PUBLISH_ADAPTER", raising=False)
    return main(["--configs", CONFIGS, "publish", *argv])


def _tokens(monkeypatch) -> None:
    monkeypatch.setenv("INSTAGRAM_ACCESS_TOKEN", "PAGE-TOKEN-123")
    monkeypatch.setenv("INSTAGRAM_IG_USER_ID", "178")
    monkeypatch.setenv("FACEBOOK_PAGE_ID", "777")


def test_the_file_is_uploaded_straight_to_meta(tmp_path, monkeypatch, meta):
    job = _ready(tmp_path, monkeypatch)
    _tokens(monkeypatch)

    assert _publish(tmp_path, monkeypatch, "--job", job.name, "--allow-live") == 0

    create, upload = meta.requests[0], meta.requests[1]
    assert create.full_url == "https://graph.facebook.com/v26.0/178/media"
    body = json.loads(create.data)
    assert body["upload_type"] == "resumable" and body["media_type"] == "REELS"
    assert "video_url" not in body and "cover_url" not in body
    assert upload.full_url.startswith("https://rupload.facebook.com/ig-api-upload/")
    assert upload.data == (job / "final.mp4").read_bytes()
    assert upload.get_header("Authorization") == "OAuth PAGE-TOKEN-123"
    assert upload.get_header("Offset") == "0"
    assert upload.get_header("File_size") == str(len(upload.data))
    record = json.loads((job / "publish.json").read_text(encoding="utf-8"))
    assert record["status"] == "published" and record["permalink"]


def test_nothing_is_sent_without_allow_live(tmp_path, monkeypatch, meta):
    job = _ready(tmp_path, monkeypatch)
    _tokens(monkeypatch)
    monkeypatch.setenv("IG_ACCOUNT_ROLE", "test")

    assert _publish(tmp_path, monkeypatch, "--job", job.name) == 1

    assert meta.requests == []


def test_connect_saves_the_page_token_for_the_right_account(tmp_path, monkeypatch, meta, capsys):
    env = tmp_path / ".env"
    env.write_text("FACEBOOK_APP_ID=app\nFACEBOOK_APP_SECRET=app-secret-value\n"
                   "FACEBOOK_USER_TOKEN=SHORT-USER-TOKEN\nKEEP=me\n", encoding="utf-8")
    for name in ("FACEBOOK_APP_ID", "FACEBOOK_APP_SECRET", "FACEBOOK_USER_TOKEN",
                 "INSTAGRAM_ACCESS_TOKEN", "INSTAGRAM_IG_USER_ID", "FACEBOOK_PAGE_ID"):
        monkeypatch.setenv(name, "")
        monkeypatch.delenv(name)

    assert _publish(tmp_path, monkeypatch, "connect") == 0

    saved = env.read_text(encoding="utf-8").splitlines()
    assert "INSTAGRAM_ACCESS_TOKEN=PAGE-TOKEN-123" in saved
    assert "INSTAGRAM_IG_USER_ID=178" in saved
    assert "FACEBOOK_PAGE_ID=777" in saved
    assert "FACEBOOK_USER_TOKEN=" in saved and "KEEP=me" in saved
    shown = capsys.readouterr()
    assert "explainit60" in shown.out
    assert "TOKEN" not in shown.out.replace("FACEBOOK_USER_TOKEN", "") and "app-secret-value" not in shown.out


def test_connect_says_what_is_missing(tmp_path, monkeypatch, meta):
    for name in ("FACEBOOK_APP_ID", "FACEBOOK_APP_SECRET", "FACEBOOK_USER_TOKEN"):
        monkeypatch.setenv(name, "")

    assert _publish(tmp_path, monkeypatch, "connect") != 0

    assert meta.requests == []


def test_connect_asks_for_the_token_hidden_when_the_file_has_none(tmp_path, monkeypatch, meta, capsys):
    env = tmp_path / ".env"
    env.write_text("FACEBOOK_APP_ID=app\nFACEBOOK_APP_SECRET=app-secret-value\nFACEBOOK_USER_TOKEN=\n",
                   encoding="utf-8")
    for name in ("FACEBOOK_APP_ID", "FACEBOOK_APP_SECRET", "FACEBOOK_USER_TOKEN",
                 "INSTAGRAM_ACCESS_TOKEN", "INSTAGRAM_IG_USER_ID", "FACEBOOK_PAGE_ID"):
        monkeypatch.setenv(name, "")
        monkeypatch.delenv(name)
    monkeypatch.setattr("studio.publish.connect._interactive", lambda: True)
    monkeypatch.setattr("getpass.getpass", lambda prompt="": "  SHORT-USER-TOKEN \n")

    assert _publish(tmp_path, monkeypatch, "connect") == 0

    assert "fb_exchange_token=SHORT-USER-TOKEN" in meta.requests[0].full_url
    assert "INSTAGRAM_ACCESS_TOKEN=PAGE-TOKEN-123" in env.read_text(encoding="utf-8")
    assert "SHORT-USER-TOKEN" not in capsys.readouterr().out


def test_connect_names_missing_permissions_and_drops_the_useless_token(tmp_path, monkeypatch, meta, capsys):
    env = tmp_path / ".env"
    env.write_text("FACEBOOK_APP_ID=app\nFACEBOOK_APP_SECRET=app-secret-value\n"
                   "FACEBOOK_USER_TOKEN=SHORT-USER-TOKEN\n", encoding="utf-8")
    for name in ("FACEBOOK_APP_ID", "FACEBOOK_APP_SECRET", "FACEBOOK_USER_TOKEN"):
        monkeypatch.setenv(name, "")
        monkeypatch.delenv(name)
    meta.granted = ["public_profile", "pages_show_list"]

    assert _publish(tmp_path, monkeypatch, "connect") == 1

    shown = capsys.readouterr().err
    assert "instagram_content_publish" in shown and "pages_manage_posts" in shown
    assert "pages_show_list" not in shown
    assert "FACEBOOK_USER_TOKEN=" in env.read_text(encoding="utf-8").splitlines()
