"""`studio publish` through a self-hosted Postiz: a draft unless --allow-live, behind the same gates."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
import yaml

from studio.cli import main
from studio.publish import postiz
from studio.publish.limits import publish_adapter
from tests.test_stage8_publish import CONFIGS, _ready

CHANNEL = {"id": "i1", "name": "explainit60", "identifier": "instagram-standalone", "profile": "explainit60"}


class _Postiz:
    def __init__(self, state: str = "PUBLISHED"):
        self.calls: list[tuple] = []
        self.state = state

    def __call__(self, method, url, headers, body):
        self.calls.append((method, url, body))
        if url.endswith("/integrations"):
            return [CHANNEL]
        if url.endswith("/upload"):
            return {"id": "m1", "path": "https://post.example.com/uploads/v.mp4"}
        if method == "POST":
            return [{"postId": "p1", "integration": "i1"}]
        return {"posts": [{"id": "p1", "state": self.state, "releaseId": "ig9",
                           "releaseURL": "https://www.instagram.com/reel/x/", "error": "media rejected"}]}

    @property
    def kinds(self) -> list[str]:
        return [body["type"] for method, url, body in self.calls if method == "POST" and url.endswith("/posts")]


@pytest.fixture
def server(monkeypatch):
    fake = _Postiz()
    monkeypatch.setattr(postiz, "http", fake)
    monkeypatch.setenv("POSTIZ_API_KEY", "k")
    monkeypatch.setenv("POSTIZ_URL", "https://post.example.com")
    monkeypatch.setenv("POSTIZ_ACCOUNT", "explainit60")
    return fake


def _publish(tmp_path: Path, monkeypatch, job: Path, *flags: str) -> int:
    monkeypatch.delenv("STUDIO_PUBLISH_ADAPTER", raising=False)
    configs = tmp_path / "configs"
    if not configs.exists():
        shutil.copytree(CONFIGS, configs)
        publish = configs / "publish.yaml"
        publish.write_text(publish.read_text(encoding="utf-8").replace("provider: graph_api", "provider: postiz"),
                           encoding="utf-8")
    return main(["--configs", str(configs), "publish", "--job", job.name, *flags])


def _record(job: Path) -> dict:
    return json.loads((job / "publish.json").read_text(encoding="utf-8"))


def test_pipeline_publishes_directly_and_postiz_stays_selectable(monkeypatch):
    monkeypatch.delenv("STUDIO_PUBLISH_ADAPTER", raising=False)
    data = yaml.safe_load((Path(CONFIGS) / "publish.yaml").read_text(encoding="utf-8"))

    assert publish_adapter(data) == "graph_api"
    assert publish_adapter({"provider": "postiz"}) == "postiz"


def test_without_allow_live_only_a_draft_is_saved(tmp_path, monkeypatch, server):
    job = _ready(tmp_path, monkeypatch)

    assert _publish(tmp_path, monkeypatch, job) == 0

    assert server.kinds == ["draft"]
    assert _record(job)["status"] == "draft"


def test_allow_live_publishes_once(tmp_path, monkeypatch, server):
    job = _ready(tmp_path, monkeypatch)

    assert _publish(tmp_path, monkeypatch, job, "--allow-live") == 0
    assert _publish(tmp_path, monkeypatch, job, "--allow-live") == 1

    assert server.kinds == ["now"]
    record = _record(job)
    assert record["status"] == "published"
    assert record["media_id"] == "ig9"
    assert record["permalink"].startswith("https://www.instagram.com/")


def test_a_rejected_post_is_reported(tmp_path, monkeypatch, server):
    server.state = "ERROR"
    job = _ready(tmp_path, monkeypatch)

    assert _publish(tmp_path, monkeypatch, job, "--allow-live") == 1

    assert _record(job)["status"] == "error"


def test_an_unconfirmed_post_is_not_called_published_or_sent_twice(tmp_path, monkeypatch, server):
    server.state = "QUEUE"
    monkeypatch.setattr(postiz.time, "sleep", lambda seconds: None)
    job = _ready(tmp_path, monkeypatch)

    assert _publish(tmp_path, monkeypatch, job, "--allow-live") == 1
    assert _publish(tmp_path, monkeypatch, job, "--allow-live") == 1

    assert server.kinds == ["now"]
    assert _record(job)["status"] == "queued"


def test_live_posting_needs_a_public_address(tmp_path, monkeypatch, server):
    monkeypatch.setenv("POSTIZ_URL", "http://localhost:4007")
    job = _ready(tmp_path, monkeypatch)

    assert _publish(tmp_path, monkeypatch, job, "--allow-live") == 1

    assert server.calls == []


def test_unapproved_video_never_reaches_postiz(tmp_path, monkeypatch, server):
    job = _ready(tmp_path, monkeypatch)
    (job / "approval.json").unlink()

    assert _publish(tmp_path, monkeypatch, job) == 1

    assert server.calls == []


def test_dry_run_sends_nothing(tmp_path, monkeypatch, server):
    job = _ready(tmp_path, monkeypatch)

    assert _publish(tmp_path, monkeypatch, job, "--dry-run") == 0

    assert server.calls == []
