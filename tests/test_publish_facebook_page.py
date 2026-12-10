"""One approved publish sends the Reel to Instagram and to the linked Facebook Page."""
from __future__ import annotations

import io
import json
import urllib.error
import urllib.parse

import pytest

from tests.test_publish_direct import _Meta, _publish, _tokens
from tests.test_stage8_publish import _ready


class _Both(_Meta):
    fail_upload = False

    def __call__(self, request, timeout=None):
        url = urllib.parse.urlsplit(request.full_url)
        if url.path.endswith("/video_reels"):
            self.requests.append(request)
            phase = json.loads(request.data).get("upload_phase")
            answer = ({"video_id": "v9", "upload_url": "https://rupload.facebook.com/video-upload/v26.0/v9"}
                      if phase == "start" else {"success": True})
        elif "/video-upload/" in url.path:
            self.requests.append(request)
            if self.fail_upload:
                raise urllib.error.URLError("connection reset")
            answer = {"success": True}
        elif url.path.endswith("/v9"):
            self.requests.append(request)
            answer = {"status": {"video_status": "ready", "publishing_phase": {"publish_status": "published"}}}
        else:
            return super().__call__(request, timeout)
        return io.BytesIO(json.dumps(answer).encode("utf-8"))

    def sent(self, ending: str) -> list:
        return [r for r in self.requests if urllib.parse.urlsplit(r.full_url).path.endswith(ending)]


@pytest.fixture
def meta(monkeypatch):
    fake = _Both()
    monkeypatch.setattr("urllib.request.urlopen", fake)
    return fake


def _record(job):
    return json.loads((job / "publish.json").read_text(encoding="utf-8"))


def _live(tmp_path, monkeypatch, job) -> int:
    return _publish(tmp_path, monkeypatch, "--job", job.name, "--allow-live")


def test_the_reel_goes_to_the_page_too(tmp_path, monkeypatch, meta):
    job = _ready(tmp_path, monkeypatch)
    _tokens(monkeypatch)

    assert _live(tmp_path, monkeypatch, job) == 0

    start, finish = meta.sent("/video_reels")
    assert start.full_url == "https://graph.facebook.com/v26.0/777/video_reels"
    done = json.loads(finish.data)
    assert done["upload_phase"] == "finish" and done["video_id"] == "v9"
    assert done["video_state"] == "PUBLISHED" and "Stop guessing" in done["description"]
    assert done["is_ai_generated"] is True
    upload = meta.sent("/video-upload/v26.0/v9")[0]
    assert upload.data == (job / "final.mp4").read_bytes()
    assert upload.get_header("Content-type") == "application/octet-stream"
    record = _record(job)
    assert record["status"] == "published"
    assert record["facebook"] == {"status": "published", "video_id": "v9"}


def test_a_failed_page_upload_can_be_retried_without_reposting_to_instagram(tmp_path, monkeypatch, meta):
    job = _ready(tmp_path, monkeypatch)
    _tokens(monkeypatch)
    meta.fail_upload = True

    assert _live(tmp_path, monkeypatch, job) == 1
    assert _record(job)["status"] == "published" and _record(job)["facebook"]["status"] == "error"

    meta.fail_upload = False
    assert _live(tmp_path, monkeypatch, job) == 0

    assert len(meta.sent("/media_publish")) == 1
    assert _record(job)["facebook"]["status"] == "published"
    assert _live(tmp_path, monkeypatch, job) == 1


def test_a_missing_page_id_stops_before_anything_is_posted(tmp_path, monkeypatch, meta):
    job = _ready(tmp_path, monkeypatch)
    _tokens(monkeypatch)
    monkeypatch.setenv("FACEBOOK_PAGE_ID", "")

    assert _live(tmp_path, monkeypatch, job) == 1

    assert meta.requests == []
