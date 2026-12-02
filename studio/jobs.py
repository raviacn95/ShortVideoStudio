from __future__ import annotations

import json
import re
import secrets
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    topic TEXT NOT NULL,
    series TEXT NOT NULL,
    mode TEXT NOT NULL,
    quality TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    params TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS stage_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id TEXT NOT NULL REFERENCES jobs(id),
    stage TEXT NOT NULL,
    status TEXT NOT NULL,
    attempt INTEGER NOT NULL,
    provider TEXT,
    dry_run INTEGER NOT NULL,
    quality TEXT NOT NULL,
    gpu_minutes REAL NOT NULL DEFAULT 0,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    error TEXT,
    artifacts TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS ix_stage_runs_job ON stage_runs(job_id, stage, id);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _slug(text: str, limit: int = 24) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:limit].strip("-") or "job"


@dataclass(frozen=True)
class Job:
    id: str
    topic: str
    series: str
    mode: str
    quality: str
    status: str
    created_at: str
    dir: Path
    params: dict[str, Any] = field(default_factory=dict)


class JobStore:
    def __init__(self, db_path: Path, jobs_dir: Path) -> None:
        self.db_path = db_path
        self.jobs_dir = jobs_dir
        db_path.parent.mkdir(parents=True, exist_ok=True)
        jobs_dir.mkdir(parents=True, exist_ok=True)
        with self._conn() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _job(self, row: sqlite3.Row) -> Job:
        return Job(
            id=row["id"],
            topic=row["topic"],
            series=row["series"],
            mode=row["mode"],
            quality=row["quality"],
            status=row["status"],
            created_at=row["created_at"],
            dir=self.jobs_dir / row["id"],
            params=json.loads(row["params"]),
        )

    def create(self, topic: str, series: str, mode: str, quality: str, params: dict[str, Any] | None = None) -> Job:
        job_id = f"{datetime.now():%Y%m%d-%H%M%S}-{_slug(topic)}-{secrets.token_hex(2)}"
        now = _now()
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO jobs (id, topic, series, mode, quality, status, created_at, updated_at, params)"
                " VALUES (?, ?, ?, ?, ?, 'created', ?, ?, ?)",
                (job_id, topic, series, mode, quality, now, now, json.dumps(params or {})),
            )
        job = self.get(job_id)
        job.dir.mkdir(parents=True, exist_ok=True)
        meta = {"id": job.id, "topic": topic, "series": series, "mode": mode, "quality": quality, "created_at": now}
        (job.dir / "job.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        return job

    def get(self, job_id: str) -> Job:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if row is None:
            raise KeyError(job_id)
        return self._job(row)

    def latest(self, unfinished: bool = True) -> Job | None:
        where = "WHERE status != 'done'" if unfinished else ""
        with self._conn() as conn:
            row = conn.execute(f"SELECT * FROM jobs {where} ORDER BY created_at DESC, rowid DESC LIMIT 1").fetchone()
        return self._job(row) if row else None

    def list(self, limit: int = 20) -> list[Job]:
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM jobs ORDER BY created_at DESC, rowid DESC LIMIT ?", (limit,)).fetchall()
        return [self._job(r) for r in rows]

    def set_status(self, job_id: str, status: str) -> None:
        with self._conn() as conn:
            conn.execute("UPDATE jobs SET status = ?, updated_at = ? WHERE id = ?", (status, _now(), job_id))

    def set_params(self, job_id: str, **updates: Any) -> Job:
        job = self.get(job_id)
        params = {**job.params, **updates}
        with self._conn() as conn:
            conn.execute("UPDATE jobs SET params = ?, updated_at = ? WHERE id = ?", (json.dumps(params), _now(), job_id))
        return self.get(job_id)

    def approve(self, job_id: str) -> Job:
        return self.set_params(job_id, approved=True)

    def start_stage(
        self, job_id: str, stage: str, attempt: int, provider: str, dry_run: bool, quality: str, gpu_minutes: float
    ) -> int:
        with self._conn() as conn:
            cur = conn.execute(
                "INSERT INTO stage_runs (job_id, stage, status, attempt, provider, dry_run, quality, gpu_minutes, started_at)"
                " VALUES (?, ?, 'running', ?, ?, ?, ?, ?, ?)",
                (job_id, stage, attempt, provider, int(dry_run), quality, gpu_minutes, _now()),
            )
            return int(cur.lastrowid)

    def finish_stage(
        self, run_id: int, status: str, artifacts: dict[str, str] | None = None, error: str | None = None
    ) -> None:
        with self._conn() as conn:
            conn.execute(
                "UPDATE stage_runs SET status = ?, finished_at = ?, error = ?, artifacts = ? WHERE id = ?",
                (status, _now(), error, json.dumps(artifacts or {}), run_id),
            )

    def mark_stale(self, job_id: str, stages: list[str]) -> None:
        last = self.last_runs(job_id)
        now = _now()
        rows = [
            (job_id, s, r["provider"], r["dry_run"], r["quality"], now, now)
            for s in stages
            if (r := last.get(s)) and r["status"] == "done"
        ]
        with self._conn() as conn:
            conn.executemany(
                "INSERT INTO stage_runs (job_id, stage, status, attempt, provider, dry_run, quality, started_at, finished_at)"
                " VALUES (?, ?, 'stale', 0, ?, ?, ?, ?, ?)",
                rows,
            )

    def last_runs(self, job_id: str) -> dict[str, dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT r.* FROM stage_runs r JOIN ("
                " SELECT stage, MAX(id) AS id FROM stage_runs WHERE job_id = ? GROUP BY stage"
                ") m ON r.id = m.id",
                (job_id,),
            ).fetchall()
        return {r["stage"]: dict(r) for r in rows}
