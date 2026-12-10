from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
from pathlib import Path

import pytest

from studio.cli import main
from studio.publish.mockclient import holder
from studio.publish.storage import holder as storage_holder
from studio.qa.approve import video_hash

ROOT = Path(__file__).resolve().parents[1]
CONFIGS = str(ROOT / "configs")
TOKEN = "IGTOKEN-do-not-leak-999"


def _cli(tmp_path: Path, monkeypatch, argv: list[str]) -> int:
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    monkeypatch.setenv("STUDIO_PUBLISH_ADAPTER", "mock")
    monkeypatch.setenv("IG_ACCOUNT_ROLE", "test")
    monkeypatch.chdir(tmp_path)
    return main(["--configs", CONFIGS, *argv])


@pytest.fixture
def instagram_login(tmp_path: Path, monkeypatch) -> None:
    """The presigned-storage path belongs to Instagram Login, which is no longer the configured default."""
    configs = tmp_path / "configs"
    shutil.copytree(ROOT / "configs", configs)
    publish = configs / "publish.yaml"
    publish.write_text(publish.read_text(encoding="utf-8").replace("login: facebook", "login: instagram"),
                       encoding="utf-8")
    monkeypatch.setattr(sys.modules[__name__], "CONFIGS", str(configs))


def _ready(tmp_path: Path, monkeypatch) -> Path:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        assert _cli(tmp_path, monkeypatch, ["new", "--topic", "publish gate"]) == 0
    job = tmp_path / "jobs" / buf.getvalue().strip()
    (job / "final.mp4").write_bytes(b"video-bytes")
    (job / "cover.jpg").write_bytes(b"\xff\xd8\xff")
    (job / "caption.txt").write_text("Stop guessing now\nAI-generated\n", encoding="utf-8")
    digest = video_hash(job / "final.mp4")
    (job / "report.json").write_text(json.dumps({"verdict": "PASS", "line": "PASS", "video_hash": digest}), encoding="utf-8")
    (job / "approval.json").write_text(json.dumps({"video_hash": digest, "report_line": "PASS"}), encoding="utf-8")
    return job


def test_unapproved_blocked(tmp_path: Path, monkeypatch) -> None:
    holder.reset()
    job = _ready(tmp_path, monkeypatch)
    (job / "approval.json").unlink()
    assert _cli(tmp_path, monkeypatch, ["publish", "--job", job.name]) == 1
    assert holder.client.writes == []


def test_changed_mp4_blocked(tmp_path: Path, monkeypatch) -> None:
    holder.reset()
    job = _ready(tmp_path, monkeypatch)
    with (job / "final.mp4").open("ab") as handle:
        handle.write(b"\x00")
    assert _cli(tmp_path, monkeypatch, ["publish", "--job", job.name]) == 1
    assert holder.client.writes == []


def test_double_publish_blocked(tmp_path: Path, monkeypatch) -> None:
    holder.reset()
    job = _ready(tmp_path, monkeypatch)
    assert _cli(tmp_path, monkeypatch, ["publish", "--job", job.name]) == 0
    assert _cli(tmp_path, monkeypatch, ["publish", "--job", job.name]) == 1
    assert holder.client.writes.count("media_publish") == 1
    body = json.loads((job / "publish.json").read_text(encoding="utf-8"))
    assert body["status"] == "published"
    assert body["media_id"]
    assert body["permalink"]


def test_daily_cap_blocked(tmp_path: Path, monkeypatch) -> None:
    holder.reset()
    for _ in range(2):
        job = _ready(tmp_path, monkeypatch)
        assert _cli(tmp_path, monkeypatch, ["publish", "--job", job.name]) == 0
    blocked = _ready(tmp_path, monkeypatch)
    assert _cli(tmp_path, monkeypatch, ["publish", "--job", blocked.name]) == 1
    assert not (blocked / "publish.json").is_file()


def test_unlisted_hold_does_not_post(tmp_path: Path, monkeypatch) -> None:
    holder.reset()
    job = _ready(tmp_path, monkeypatch)
    (job / "publish.json").write_text(json.dumps({"status": "held", "privacy": "unlisted", "posted": False}), encoding="utf-8")
    assert _cli(tmp_path, monkeypatch, ["publish", "--job", job.name]) == 0
    assert holder.client.writes == []
    body = json.loads((job / "publish.json").read_text(encoding="utf-8"))
    assert body["status"] == "held"
    assert body["posted"] is False


def test_dry_run_no_writes(tmp_path: Path, monkeypatch) -> None:
    holder.reset()
    job = _ready(tmp_path, monkeypatch)
    assert _cli(tmp_path, monkeypatch, ["publish", "--job", job.name, "--dry-run"]) == 0
    assert holder.client.writes == []
    body = json.loads((job / "publish.json").read_text(encoding="utf-8"))
    assert body["status"] == "dry_run"
    assert body["writes"] == 0


def test_retry_does_not_duplicate(tmp_path: Path, monkeypatch) -> None:
    holder.reset()
    holder.client.drop_after_publish = True
    job = _ready(tmp_path, monkeypatch)
    assert _cli(tmp_path, monkeypatch, ["publish", "--job", job.name]) == 0
    assert holder.client.writes.count("media_publish") == 1
    assert "list_recent" in holder.client.reads
    body = json.loads((job / "publish.json").read_text(encoding="utf-8"))
    assert body["status"] == "published"


@pytest.mark.usefixtures("instagram_login")
def test_storage_deleted_on_terminal_failure(tmp_path: Path, monkeypatch) -> None:
    holder.reset()
    storage_holder.reset()
    holder.client.force_status = "ERROR"
    job = _ready(tmp_path, monkeypatch)
    assert _cli(tmp_path, monkeypatch, ["publish", "--job", job.name]) == 1
    store = storage_holder.current
    assert store is not None and store.deleted and store.keys == []


@pytest.mark.usefixtures("instagram_login")
def test_storage_deleted_and_url_hidden(tmp_path: Path, monkeypatch) -> None:
    holder.reset()
    storage_holder.reset()
    job = _ready(tmp_path, monkeypatch)
    assert _cli(tmp_path, monkeypatch, ["publish", "--job", job.name]) == 0
    store = storage_holder.current
    assert store is not None and store.deleted and store.keys == []
    text = (job / "run.log").read_text(encoding="utf-8") + (job / "publish.json").read_text(encoding="utf-8")
    for url in store.urls:
        assert url not in text


def test_token_not_in_logs(tmp_path: Path, monkeypatch) -> None:
    holder.reset()
    monkeypatch.setenv("INSTAGRAM_ACCESS_TOKEN", TOKEN)
    job = _ready(tmp_path, monkeypatch)
    assert _cli(tmp_path, monkeypatch, ["publish", "--job", job.name, "--dry-run"]) == 0
    text = (job / "run.log").read_text(encoding="utf-8")
    assert TOKEN not in text
    assert "[redacted]" in text
