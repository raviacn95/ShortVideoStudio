from __future__ import annotations

import json
from typing import Any

from studio.jobs import Job, JobStore
from studio.pipeline import RunContext, RunOptions, Runner
from studio.qa.approve import video_hash
from studio.qa.checks import run_checks
from studio.qa.limits import load_limits


def execute(job: Job, ctx: RunContext) -> dict[str, str]:
    limits = load_limits(ctx.cfg)
    fix = bool(job.params.get("qa_fix"))
    report = _evaluate(job, ctx, limits, retries=[])
    _write(job, report)
    if fix and report["verdict"] != "PASS" and not report["compliance_failed"]:
        stages = list(dict.fromkeys(c["fix_stage"] for c in report["checks"] if not c["pass"] and c.get("fix_stage")))
        store = JobStore(ctx.cfg.path("db"), ctx.cfg.path("jobs"))
        for stage in stages:
            if stage not in ctx.cfg.stages:
                continue
            Runner(ctx.cfg, store).run(job, RunOptions(quality=job.quality, dry_run=ctx.dry_run, only_stage=stage, force=True))
        report = _evaluate(job, ctx, limits, retries=stages)
        if report["verdict"] != "PASS":
            report["verdict"] = "BLOCK"
            report["line"] = f"BLOCK({report['reason']})"
        _write(job, report)
    ctx.log.info("qa_verdict", extra={"job_id": job.id, "line": report["line"]})
    return {"report": "report.json"}


def _evaluate(job: Job, ctx: RunContext, limits: dict[str, Any], retries: list[str]) -> dict[str, Any]:
    checks = run_checks(job, ctx.cfg, limits)
    failed = [c for c in checks if not c["pass"]]
    compliance = [c for c in failed if c["family"] == "compliance"]
    final = job.dir / "final.mp4"
    digest = video_hash(final) if final.is_file() else ""
    if not failed:
        verdict, line, reason, stage = "PASS", "PASS", "", None
    elif compliance:
        reason = compliance[0]["reason"] or compliance[0]["id"]
        verdict, line, stage = "BLOCK", f"BLOCK({reason})", None
    else:
        stage = next(c["fix_stage"] for c in failed if c.get("fix_stage"))
        reason = failed[0]["reason"] or failed[0]["id"]
        verdict, line = "FIX", f"FIX({stage})"
    return {
        "verdict": verdict,
        "line": line,
        "reason": reason,
        "fix_stage": stage,
        "video_hash": digest,
        "quality": job.quality,
        "checks": checks,
        "retries": retries,
        "compliance_failed": bool(compliance),
    }


def _write(job: Job, report: dict[str, Any]) -> None:
    n = 1
    while (job.dir / f"report_v{n}.json").is_file():
        n += 1
    text = json.dumps(report, indent=2)
    (job.dir / f"report_v{n}.json").write_text(text, encoding="utf-8")
    (job.dir / "report.json").write_text(text, encoding="utf-8")
