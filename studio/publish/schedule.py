from __future__ import annotations

import os
from datetime import datetime, timezone

from studio.config import Config
from studio.jobs import JobStore
from studio.pipeline import OK_STATUSES, RunOptions, Runner
from studio.publish.limits import load_publish, zone
from studio.publish.queue import add_schedule, cancel_schedule, due_schedule, list_schedule, mark_schedule


def _adapter() -> str:
    return "publish_mock" if os.environ.get("STUDIO_PUBLISH_ADAPTER") == "mock" else "graph_api"


def _parse_at(text: str, tzname: str) -> str:
    local = datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=zone(tzname))
    return local.astimezone(timezone.utc).isoformat(timespec="seconds")


def add(cfg: Config, store: JobStore, job_id: str, at: str) -> int:
    store.get(job_id)
    limits = load_publish(cfg)
    run_at = _parse_at(at, str(limits.get("timezone") or "UTC"))
    row_id = add_schedule(cfg.path("db"), job_id, run_at)
    print(row_id)
    return 0


def listing(cfg: Config) -> int:
    limits = load_publish(cfg)
    slots = ", ".join(limits.get("best_times") or [])
    print(f"best_times {slots}")
    for row in list_schedule(cfg.path("db")):
        print(f"{row['id']}  {row['status']:<10} {row['run_at']}  {row['job_id']}")
    return 0


def run_due(cfg: Config, store: JobStore, *, dry_run: bool, allow_live: bool) -> int:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rc = 0
    for row in due_schedule(cfg.path("db"), now):
        try:
            job = store.get(row["job_id"])
        except KeyError:
            mark_schedule(cfg.path("db"), int(row["id"]), "failed", "no such job")
            rc = 1
            continue
        store.set_params(job.id, allow_live=allow_live)
        results = Runner(cfg, store).run(job, RunOptions(
            quality=job.quality,
            dry_run=dry_run,
            only_stage="publish",
            force=True,
            provider_override=_adapter(),
        ))
        ok = all(item.status in OK_STATUSES for item in results)
        if dry_run:
            print(f"{row['id']} dry_run {'ok' if ok else 'blocked'}")
        else:
            err = next((item.error for item in results if item.error), None)
            mark_schedule(cfg.path("db"), int(row["id"]), "posted" if ok else "failed", err)
        if not ok:
            rc = 1
    return rc


def cancel(cfg: Config, row_id: int) -> int:
    if not cancel_schedule(cfg.path("db"), row_id):
        print("not queued")
        return 1
    print(f"cancelled {row_id}")
    return 0
