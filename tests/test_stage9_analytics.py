from __future__ import annotations

import logging
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

from studio.analytics.fetch import fetch_due
from studio.analytics.insights import build
from studio.analytics.learned import applied_patterns, read_learned
from studio.analytics.report import render
from studio.analytics.store import connect, save_metric
from studio.cli import main
from studio.config import load_config
from studio.log import JsonFormatter
from studio.publish.redact import install
from studio.story.generate import generate
from adapters.insights_mock import holder

ROOT = Path(__file__).resolve().parents[1]
TOKEN = "IGTOKEN-analytics-do-not-leak"


def _cfg(tmp_path: Path, monkeypatch):
    dest = tmp_path / "configs"
    shutil.copytree(ROOT / "configs", dest)
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    monkeypatch.setenv("STUDIO_ANALYTICS_ADAPTER", "mock")
    return load_config(dest)


def _post(cfg, media_id: str, *, days_ago: int, topic: str, hook: str, variant: str, score_boost: float = 0) -> None:
    published = (datetime.now(timezone.utc) - timedelta(days=days_ago)).isoformat(timespec="seconds")
    conn = connect(cfg.path("db"))
    try:
        with conn:
            conn.execute(
                "INSERT INTO posts (job_id, media_id, published_at, topic, hook_text, hook_variant, series, duration, posted_slot)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (media_id, media_id, published, topic, hook, variant, "job-hunt-hacks", 20, "Mon-19"),
            )
    finally:
        conn.close()
    if score_boost:
        save_metric(cfg.path("db"), media_id, "7d", published, {
            "views": 100 + score_boost,
            "reach": 50,
            "likes": 1,
            "comments": 1,
            "shares": score_boost,
            "saves": 1,
            "avg_watch_time": 8,
            "followers": 1000,
        })


def test_small_sample_guard(tmp_path: Path, monkeypatch) -> None:
    cfg = _cfg(tmp_path, monkeypatch)
    for i in range(3):
        _post(cfg, f"m{i}", days_ago=2, topic="resume", hook="Stop guessing", variant="0", score_boost=10)
    text = render(cfg, 30)
    assert "not enough data" in text
    assert "n=3" in text


def test_windows_not_refetched(tmp_path: Path, monkeypatch) -> None:
    cfg = _cfg(tmp_path, monkeypatch)
    holder.reset()
    holder.client.rate_once = True
    _post(cfg, "reel-1", days_ago=8, topic="resume", hook="Stop guessing", variant="0")
    assert fetch_due(cfg, holder.client) == 3
    calls = len(holder.client.calls)
    assert fetch_due(cfg, holder.client) == 0
    assert len(holder.client.calls) == calls


def test_learned_not_applied_until_apply(tmp_path: Path, monkeypatch) -> None:
    cfg = _cfg(tmp_path, monkeypatch)
    for i in range(12):
        _post(cfg, f"p{i}", days_ago=3, topic="resume proof" if i < 8 else "fluff", hook="Stop guessing now", variant=str(i % 2), score_boost=20 if i < 8 else 1)
    series = cfg.series_cfg("job-hunt-hacks")
    before = generate("resume proof", series, series_id="job-hunt-hacks")
    build(cfg, 30)
    data = read_learned(cfg.configs_dir)
    assert data.get("applied") is False
    assert data.get("model")
    assert applied_patterns(cfg.configs_dir) == []
    same = generate("resume proof", series, series_id="job-hunt-hacks", learned=applied_patterns(cfg.configs_dir) or None)
    assert same["hook"]["text"] == before["hook"]["text"]
    assert main(["--configs", str(cfg.configs_dir), "analytics", "apply"]) == 0
    assert applied_patterns(cfg.configs_dir)


def test_tokens_not_in_logs(tmp_path: Path, monkeypatch) -> None:
    cfg = _cfg(tmp_path, monkeypatch)
    holder.reset()
    monkeypatch.setenv("INSTAGRAM_ACCESS_TOKEN", TOKEN)
    _post(cfg, "reel-log", days_ago=8, topic="resume", hook="Stop guessing", variant="1")
    path = tmp_path / "analytics.log"
    handler = logging.FileHandler(path, encoding="utf-8")
    handler.setFormatter(JsonFormatter())
    logging.getLogger("studio").addHandler(handler)
    install()
    try:
        fetch_due(cfg, holder.client)
    finally:
        logging.getLogger("studio").removeHandler(handler)
        handler.close()
    text = path.read_text(encoding="utf-8")
    assert TOKEN not in text
    assert "[redacted]" in text
