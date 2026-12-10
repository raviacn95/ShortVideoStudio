"""Uploading a finished video to YouTube straight from this PC, with no outside service in between."""
from __future__ import annotations

import importlib.util
import io
import json
import urllib.error
import urllib.parse
from email.message import Message
from pathlib import Path

import pytest

from studio.pipeline import FatalStageError
from studio.publish import youtube

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("post_youtube", ROOT / "scripts" / "post_youtube.py")
py = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(py)

SESSION = "https://www.googleapis.com/upload/youtube/v3/videos?upload_id=abc"


class _Reply(io.BytesIO):
    def __init__(self, body: dict, headers: dict | None = None) -> None:
        super().__init__(json.dumps(body).encode("utf-8"))
        self.headers = Message()
        for key, value in (headers or {}).items():
            self.headers[key] = value


class _Google:
    def __init__(self) -> None:
        self.requests: list = []
        self.bodies: list[bytes] = []
        self.session = SESSION
        self.fail: str = ""

    def __call__(self, req, timeout=0):
        data = req.data.read() if hasattr(req.data, "read") else (req.data or b"")
        self.requests.append(req)
        self.bodies.append(data)
        url = req.full_url
        if self.fail and self.fail in url and not (self.fail == "upload_id" and req.get_method() != "PUT"):
            raise urllib.error.HTTPError(url, 403, "no", Message(), io.BytesIO(b'{"error":{"message":"nope"}}'))
        if "oauth2.googleapis.com/token" in url:
            return _Reply({"access_token": "ACCESS-TOKEN-XYZ", "refresh_token": "REFRESH-TOKEN-XYZ"})
        if "/youtube/v3/channels" in url:
            return _Reply({"items": [{"id": "UC1", "snippet": {"title": "ExplainiT60"}}]})
        if "thumbnails/set" in url:
            return _Reply({"items": []})
        if req.get_method() == "PUT":
            return _Reply({"id": "VID123", "status": {"privacyStatus": "public"}})
        return _Reply({}, {"Location": self.session})

    def sent(self, part: str) -> list:
        return [r for r in self.requests if part in r.full_url]


@pytest.fixture
def google(monkeypatch, tmp_path):
    fake = _Google()
    monkeypatch.setattr("urllib.request.urlopen", fake)
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    monkeypatch.setenv("YOUTUBE_CLIENT_ID", "client-id-123")
    monkeypatch.setenv("YOUTUBE_CLIENT_SECRET", "client-secret-123")
    monkeypatch.setenv("YOUTUBE_REFRESH_TOKEN", "refresh-token-123")
    monkeypatch.setenv("YOUTUBE_CHANNEL_TITLE", "ExplainiT60")
    return fake


def _files(tmp_path: Path) -> list[str]:
    video, text, thumb = tmp_path / "story.mp4", tmp_path / "yt.txt", tmp_path / "thumb.jpg"
    video.write_bytes(b"video-bytes")
    text.write_text("My title\n\nMy description\n0:00 Start\n", encoding="utf-8")
    thumb.write_bytes(b"jpeg-bytes")
    return [str(video), "--text-file", str(text), "--thumbnail", str(thumb)]


def test_without_yes_it_only_shows_what_would_be_uploaded(tmp_path, google, capsys):
    assert py.run([*_files(tmp_path), "--privacy", "public"]) == 0

    shown = capsys.readouterr().out
    assert "ExplainiT60" in shown and "My title" in shown and "public" in shown and "--yes" in shown
    assert google.requests == []


def test_yes_uploads_once_with_the_title_privacy_and_thumbnail(tmp_path, google, capsys):
    args = [*_files(tmp_path), "--privacy", "public", "--ai", "--yes"]

    assert py.run(args) == 0
    assert py.run(args) == 1

    start = next(i for i, r in enumerate(google.requests) if "uploadType=resumable" in r.full_url)
    meta = json.loads(google.bodies[start])
    assert meta["snippet"]["title"] == "My title"
    assert meta["snippet"]["description"].startswith("My description")
    assert meta["status"] == {"privacyStatus": "public", "selfDeclaredMadeForKids": False,
                              "containsSyntheticMedia": True}
    assert b"video-bytes" in google.bodies
    assert len(google.sent("thumbnails/set")) == 1
    assert "https://youtu.be/VID123" in capsys.readouterr().out


def test_a_refused_thumbnail_keeps_the_uploaded_video(tmp_path, google, capsys):
    google.fail = "thumbnails/set"

    assert py.run([*_files(tmp_path), "--privacy", "public", "--yes"]) == 0

    shown = capsys.readouterr().out
    assert "youtu.be/VID123" in shown and "thumbnail" in shown.lower()


def test_an_unconfirmed_upload_is_not_sent_again(tmp_path, google, capsys):
    args = [*_files(tmp_path), "--privacy", "public", "--yes"]
    google.fail = "upload_id"
    assert py.run(args) == 1
    google.fail = ""

    assert py.run(args) == 1

    assert "check your channel" in capsys.readouterr().err.lower()


def test_yes_needs_a_privacy_choice(tmp_path, google):
    assert py.run([*_files(tmp_path), "--yes"]) == 1
    assert google.requests == []


def test_an_upload_address_outside_google_is_refused(tmp_path, google, capsys):
    google.session = "https://example.com/steal"

    assert py.run([*_files(tmp_path), "--privacy", "public", "--yes"]) == 1

    assert not google.sent("example.com")


def test_not_connected_says_how_to_connect(tmp_path, google, monkeypatch, capsys):
    monkeypatch.delenv("YOUTUBE_REFRESH_TOKEN")

    assert py.run([*_files(tmp_path), "--privacy", "public", "--yes"]) == 1

    assert "--connect" in capsys.readouterr().err


def test_connect_saves_the_sign_in_without_printing_secrets(tmp_path, google, monkeypatch, capsys):
    client = tmp_path / "client_secret.json"
    client.write_text(json.dumps({"installed": {"client_id": "new-client-id",
                                                "client_secret": "new-client-secret"}}), encoding="utf-8")
    seen = {}

    def approve(auth_url_for):
        seen["url"] = auth_url_for("http://127.0.0.1:5000", "state1")
        return "auth-code", "http://127.0.0.1:5000"

    monkeypatch.setattr(youtube, "wait_for_code", approve)

    assert py.run(["--connect", str(client)]) == 0

    env = (tmp_path / ".env").read_text(encoding="utf-8")
    assert "YOUTUBE_REFRESH_TOKEN=REFRESH-TOKEN-XYZ" in env and "YOUTUBE_CHANNEL_TITLE=ExplainiT60" in env
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(seen["url"]).query)
    assert query["code_challenge_method"] == ["S256"] and query["access_type"] == ["offline"]
    shown = capsys.readouterr()
    assert "ExplainiT60" in shown.out
    for secret in ("new-client-secret", "REFRESH-TOKEN-XYZ", "ACCESS-TOKEN-XYZ"):
        assert secret not in shown.out + shown.err


def test_a_title_that_youtube_would_refuse_stops_early(tmp_path):
    with pytest.raises(FatalStageError):
        youtube.check_text("x" * 101, "fine")
    with pytest.raises(FatalStageError):
        youtube.check_text("ok", "has <angle> brackets")


def test_connect_without_a_file_uses_the_values_in_env(tmp_path, google, monkeypatch, capsys):
    monkeypatch.setattr(youtube, "wait_for_code", lambda url_for: ("code", "http://127.0.0.1:5000"))

    assert py.run(["--connect"]) == 0

    assert "YOUTUBE_REFRESH_TOKEN=REFRESH-TOKEN-XYZ" in (tmp_path / ".env").read_text(encoding="utf-8")
