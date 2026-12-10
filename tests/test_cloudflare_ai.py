from __future__ import annotations

import base64
import io
import json
import urllib.error

import cv2
import numpy as np
import pytest

import adapters.ai_stills as ai_stills
import adapters.cloudflare_ai as cf


@pytest.fixture(autouse=True)
def _creds(monkeypatch):
    monkeypatch.setattr(cf, "credentials", lambda: ("acct", "tok"))
    monkeypatch.setattr(cf, "_exhausted", False)
    monkeypatch.setattr(cf.time, "sleep", lambda s: None)


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _square_jpeg() -> str:
    ok, buf = cv2.imencode(".jpg", np.full((1024, 1024, 3), 90, np.uint8))
    return base64.b64encode(buf.tobytes()).decode()


def test_square_flux_still_becomes_a_portrait_crop(monkeypatch, tmp_path) -> None:
    seen = {}

    def fake(req, timeout):
        seen["url"], seen["auth"], seen["body"] = req.full_url, req.get_header("Authorization"), json.loads(req.data)
        return _Resp(json.dumps({"success": True, "result": {"image": _square_jpeg()}}).encode())

    monkeypatch.setattr(cf.urllib.request, "urlopen", fake)
    dest = tmp_path / "a.jpg"
    cf.fetch_still("a stickman", dest)
    assert cv2.imread(str(dest)).shape[:2] == (1024, 576)
    assert seen["url"].endswith("/accounts/acct/ai/run/@cf/black-forest-labs/flux-1-schnell")
    assert seen["auth"] == "Bearer tok" and seen["body"] == {"prompt": "a stickman", "steps": 4}


def test_spent_daily_quota_stops_cloudflare_and_falls_back(monkeypatch, tmp_path) -> None:
    def refuse(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 429, "x", {}, io.BytesIO(b'{"errors":[{"code":4006,"message":"used up your daily free allocation of 10,000 neurons"}]}'))

    monkeypatch.setattr(cf.urllib.request, "urlopen", refuse)
    with pytest.raises(cf.Exhausted):
        cf.fetch_still("x", tmp_path / "a.jpg")
    assert not cf.available()
    called = []
    monkeypatch.setattr(ai_stills.pollinations, "fetch_still", lambda p, s, d, attempts: called.append(p))
    assert ai_stills.fetch("y", 1, tmp_path / "b.jpg") == "pollinations" and called == ["y"]


def test_busy_service_is_retried(monkeypatch, tmp_path) -> None:
    calls = []

    def flaky(req, timeout):
        calls.append(1)
        if len(calls) == 1:
            raise urllib.error.HTTPError(req.full_url, 503, "busy", {}, io.BytesIO(b"busy"))
        return _Resp(json.dumps({"success": True, "result": {"image": _square_jpeg()}}).encode())

    monkeypatch.setattr(cf.urllib.request, "urlopen", flaky)
    cf.fetch_still("x", tmp_path / "a.jpg")
    assert len(calls) == 2 and cf.available()


def test_cached_still_remembers_its_source(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(cf, "fetch_still", lambda prompt, dest: dest.write_bytes(b"jpg"))
    still = tmp_path / "c.jpg"
    assert ai_stills.fetch("x", 1, still) == "cloudflare"
    assert ai_stills.source_of(still) == "cloudflare"
    assert ai_stills.source_of(tmp_path / "old.jpg") == "pollinations"
