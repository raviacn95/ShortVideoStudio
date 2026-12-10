"""Posting a finished video file that is not a pipeline job (heritage, kids, collage scripts)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from tests.test_publish_facebook_page import _Both

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("post_video", ROOT / "scripts" / "post_video.py")
pv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pv)


@pytest.fixture
def meta(monkeypatch, tmp_path):
    fake = _Both()
    monkeypatch.setattr("urllib.request.urlopen", fake)
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    monkeypatch.setenv("INSTAGRAM_ACCESS_TOKEN", "PAGE-TOKEN-123")
    monkeypatch.setenv("INSTAGRAM_IG_USER_ID", "178")
    monkeypatch.setenv("FACEBOOK_PAGE_ID", "777")
    return fake


def _files(tmp_path: Path) -> list[str]:
    video, caption = tmp_path / "story.mp4", tmp_path / "caption.txt"
    video.write_bytes(b"video-bytes")
    caption.write_text("Stop guessing now\nAI-generated\n", encoding="utf-8")
    return [str(video), "--caption-file", str(caption)]


def test_without_yes_it_only_shows_what_would_be_posted(tmp_path, meta, capsys):
    assert pv.run(_files(tmp_path)) == 0

    shown = capsys.readouterr().out
    assert "explainit60" in shown and "Stop guessing" in shown and "--yes" in shown
    assert meta.requests == []


def test_yes_posts_to_instagram_and_the_page_once(tmp_path, meta, capsys):
    args = _files(tmp_path)

    assert pv.run([*args, "--yes"]) == 0
    assert pv.run([*args, "--yes"]) == 1

    assert len(meta.sent("/media_publish")) == 1
    assert len(meta.sent("/video_reels")) == 2
    assert "https://www.instagram.com/reel/x/" in capsys.readouterr().out


def test_a_video_too_long_for_a_page_reel_goes_to_instagram_only(tmp_path, meta, monkeypatch, capsys):
    monkeypatch.setattr(pv, "_seconds", lambda video: 285.0)

    assert pv.run([*_files(tmp_path), "--yes"]) == 0

    assert len(meta.sent("/media_publish")) == 1
    assert meta.sent("/video_reels") == []
    assert "Facebook" in capsys.readouterr().out


def test_cover_at_sends_that_frame_to_instagram_as_the_cover(tmp_path, meta):
    assert pv.run([*_files(tmp_path), "--cover-at", "185", "--yes"]) == 0

    started = next(r for r in meta.requests if r.full_url.endswith("/178/media"))
    assert json.loads(started.data)["thumb_offset"] == 185000
