"""Posting a finished video through a self-hosted Postiz, without ever publishing by accident."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("postiz_post", ROOT / "scripts" / "postiz_post.py")
pp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pp)

ENV = {"POSTIZ_API_KEY": "k", "POSTIZ_URL": "https://post.example.com"}
CHANNELS = [{"id": "i1", "name": "explainit60", "identifier": "instagram-standalone", "profile": "explainit60"}]


class _Postiz:
    def __init__(self):
        self.calls = []

    def __call__(self, method, url, headers, body):
        self.calls.append((method, url, headers, body))
        if url.endswith("/integrations"):
            return CHANNELS
        if url.endswith("/upload"):
            return {"id": "m1", "path": "https://post.example.com/uploads/v.mp4"}
        return [{"postId": "p1"}]


def _files(tmp_path):
    video, caption = tmp_path / "v.mp4", tmp_path / "c.txt"
    video.write_bytes(b"\x00\x00\x00\x18ftypmp42")
    caption.write_text("पहली पंक्ति\nदूसरी", encoding="utf-8")
    return video, caption


def _run(tmp_path, *flags, env=ENV):
    video, caption = _files(tmp_path)
    server = _Postiz()
    pp.run([str(video), "--caption-file", str(caption), "--account", "explainit60", *flags], env=env, send=server)
    return server


def test_default_only_saves_a_draft(tmp_path):
    server = _run(tmp_path)

    body = server.calls[-1][3]
    assert body["type"] == "draft"
    post = body["posts"][0]
    assert post["integration"] == {"id": "i1"}
    assert post["value"][0]["image"] == [{"id": "m1", "path": "https://post.example.com/uploads/v.mp4"}]
    assert post["settings"] == {"__type": "instagram-standalone", "post_type": "post", "made_with_ai": True}
    assert server.calls[0][2]["Authorization"] == "k"


def test_publishing_needs_an_explicit_yes(tmp_path):
    assert _run(tmp_path, "--now", "--yes").calls[-1][3]["type"] == "now"

    with pytest.raises(SystemExit, match="--yes"):
        _run(tmp_path, "--now")


def test_publishing_from_a_private_address_is_refused(tmp_path):
    local = {**ENV, "POSTIZ_URL": "http://localhost:4007"}

    with pytest.raises(SystemExit, match="public https"):
        _run(tmp_path, "--now", "--yes", env=local)


def test_unknown_account_names_the_connected_ones(tmp_path):
    video, caption = _files(tmp_path)

    with pytest.raises(SystemExit, match="explainit60"):
        pp.run([str(video), "--caption-file", str(caption), "--account", "someone"], env=ENV, send=_Postiz())


def test_missing_key_says_where_to_get_it(tmp_path):
    with pytest.raises(SystemExit, match="POSTIZ_API_KEY"):
        _run(tmp_path, env={"POSTIZ_URL": "https://post.example.com"})


def test_upload_sends_the_file_as_a_form(tmp_path):
    video, _ = _files(tmp_path)

    content_type, payload = pp.multipart(video)

    assert content_type.startswith("multipart/form-data; boundary=")
    assert b'name="file"; filename="v.mp4"' in payload and video.read_bytes() in payload
