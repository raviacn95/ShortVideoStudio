from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS ig_posts (
    job_id TEXT PRIMARY KEY,
    day TEXT NOT NULL,
    published_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS schedule (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id TEXT NOT NULL,
    run_at TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    error TEXT
);
"""


def _conn(db: Path) -> sqlite3.Connection:
    db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def count_posts_on(db: Path, day: str) -> int:
    conn = _conn(db)
    try:
        row = conn.execute("SELECT COUNT(*) AS n FROM ig_posts WHERE day = ?", (day,)).fetchone()
        return int(row["n"])
    finally:
        conn.close()


def record_post(db: Path, job_id: str, day: str, published_at: str) -> None:
    conn = _conn(db)
    try:
        with conn:
            conn.execute(
                "INSERT OR IGNORE INTO ig_posts (job_id, day, published_at) VALUES (?, ?, ?)",
                (job_id, day, published_at),
            )
    finally:
        conn.close()


def add_schedule(db: Path, job_id: str, run_at: str) -> int:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    conn = _conn(db)
    try:
        with conn:
            cur = conn.execute(
                "INSERT INTO schedule (job_id, run_at, status, created_at) VALUES (?, ?, 'queued', ?)",
                (job_id, run_at, now),
            )
            return int(cur.lastrowid)
    finally:
        conn.close()


def list_schedule(db: Path) -> list[sqlite3.Row]:
    conn = _conn(db)
    try:
        return list(conn.execute("SELECT * FROM schedule ORDER BY run_at, id").fetchall())
    finally:
        conn.close()


def due_schedule(db: Path, now_iso: str) -> list[sqlite3.Row]:
    conn = _conn(db)
    try:
        return list(
            conn.execute(
                "SELECT * FROM schedule WHERE status = 'queued' AND run_at <= ? ORDER BY run_at, id",
                (now_iso,),
            ).fetchall()
        )
    finally:
        conn.close()


def mark_schedule(db: Path, row_id: int, status: str, error: str | None = None) -> None:
    conn = _conn(db)
    try:
        with conn:
            conn.execute("UPDATE schedule SET status = ?, error = ? WHERE id = ?", (status, error, row_id))
    finally:
        conn.close()


def cancel_schedule(db: Path, row_id: int) -> bool:
    conn = _conn(db)
    try:
        with conn:
            cur = conn.execute(
                "UPDATE schedule SET status = 'cancelled' WHERE id = ? AND status = 'queued'",
                (row_id,),
            )
            return cur.rowcount > 0
    finally:
        conn.close()
