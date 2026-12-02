from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

from studio.jobs import Job
from studio.publish.limits import zone

SCHEMA = """
CREATE TABLE IF NOT EXISTS posts (
    job_id TEXT PRIMARY KEY,
    media_id TEXT NOT NULL,
    published_at TEXT NOT NULL,
    topic TEXT,
    hook_text TEXT,
    hook_variant TEXT,
    series TEXT,
    duration REAL,
    posted_slot TEXT
);
CREATE TABLE IF NOT EXISTS metrics (
    media_id TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    window TEXT NOT NULL,
    views REAL,
    reach REAL,
    likes REAL,
    comments REAL,
    shares REAL,
    saves REAL,
    avg_watch_time REAL,
    followers REAL,
    PRIMARY KEY (media_id, window)
);
"""


def connect(db: Path) -> sqlite3.Connection:
    db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def remember_post(db: Path, job: Job, media_id: str, published_at: str, tzname: str) -> None:
    script: dict = {}
    path = job.dir / "script.json"
    if path.is_file():
        script = json.loads(path.read_text(encoding="utf-8"))
    hook = script.get("hook") or {}
    duration = sum(float(b.get("duration") or 0) for b in script.get("beats") or [])
    local = datetime.fromisoformat(published_at)
    if local.tzinfo is None:
        local = local.replace(tzinfo=zone("UTC"))
    local = local.astimezone(zone(tzname))
    slot = f"{local.strftime('%a')}-{local.hour:02d}"
    conn = connect(db)
    try:
        with conn:
            conn.execute(
                "INSERT OR REPLACE INTO posts (job_id, media_id, published_at, topic, hook_text, hook_variant, series, duration, posted_slot)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    job.id,
                    media_id,
                    published_at,
                    script.get("topic") or job.topic,
                    hook.get("text"),
                    str(hook.get("variant")) if hook.get("variant") is not None else None,
                    script.get("series") or job.series,
                    duration,
                    slot,
                ),
            )
    finally:
        conn.close()


def posts_since(db: Path, since_iso: str) -> list[sqlite3.Row]:
    conn = connect(db)
    try:
        return list(conn.execute("SELECT * FROM posts WHERE published_at >= ? ORDER BY published_at", (since_iso,)).fetchall())
    finally:
        conn.close()


def all_posts(db: Path) -> list[sqlite3.Row]:
    conn = connect(db)
    try:
        return list(conn.execute("SELECT * FROM posts ORDER BY published_at").fetchall())
    finally:
        conn.close()


def has_window(db: Path, media_id: str, window: str) -> bool:
    conn = connect(db)
    try:
        row = conn.execute("SELECT 1 FROM metrics WHERE media_id = ? AND window = ?", (media_id, window)).fetchone()
        return row is not None
    finally:
        conn.close()


def save_metric(db: Path, media_id: str, window: str, fetched_at: str, values: dict) -> None:
    conn = connect(db)
    try:
        with conn:
            conn.execute(
                "INSERT OR REPLACE INTO metrics (media_id, fetched_at, window, views, reach, likes, comments, shares, saves, avg_watch_time, followers)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    media_id,
                    fetched_at,
                    window,
                    values.get("views"),
                    values.get("reach"),
                    values.get("likes"),
                    values.get("comments"),
                    values.get("shares"),
                    values.get("saves"),
                    values.get("avg_watch_time"),
                    values.get("followers"),
                ),
            )
    finally:
        conn.close()


def metrics_for(db: Path, media_id: str) -> list[sqlite3.Row]:
    conn = connect(db)
    try:
        return list(conn.execute("SELECT * FROM metrics WHERE media_id = ? ORDER BY fetched_at", (media_id,)).fetchall())
    finally:
        conn.close()
