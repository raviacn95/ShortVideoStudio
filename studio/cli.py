from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Callable

from studio.ai import AI_MODES
from studio.config import QUALITIES, Config, ConfigError, load_config
from studio.jobs import Job, JobStore
from studio.log import setup_logging
from studio.pipeline import OK_STATUSES, RunOptions, Runner, StageResult

MODES = ("reel", "lyrics")


class UsageError(Exception):
    pass


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="studio", description="VideoStudio: topic -> 9:16 Reel -> Instagram")
    parser.add_argument("--configs", type=Path, help="configs dir (default ./configs)")
    parser.add_argument("--log-level", default="INFO")
    parser.add_argument("--ai", choices=AI_MODES, help="auto: AI when available, else non-AI fallback (default); on: require AI; off: never call AI. Env: STUDIO_AI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    new = sub.add_parser("new", help="create a job")
    _job_args(new, topic_required=True)

    run = sub.add_parser("run", help="run the pipeline for a job")
    run.add_argument("job_id", nargs="?")
    _job_args(run, topic_required=False)
    run.add_argument("--dry-run", action="store_true", help="no GPU, no posting")
    run.add_argument("--stage", help="run one stage only")
    run.add_argument("--resume", action="store_true", help="continue the latest unfinished job")
    run.add_argument("--budget", type=float, metavar="GPU_MIN", help="max GPU minutes for this run")
    run.add_argument("--force", action="store_true", help="ignore cached stage outputs")

    auto = sub.add_parser("auto", help="run story through QA; voice uses OpenVoice when voice_out exists")
    auto.add_argument("job_id", nargs="?")
    _job_args(auto, topic_required=False)
    auto.add_argument("--profile", default="host")
    auto.add_argument("--resume", action="store_true")

    status = sub.add_parser("status", help="show stage state for a job")
    status.add_argument("job_id", nargs="?")

    ls = sub.add_parser("list", help="list recent jobs")
    ls.add_argument("--limit", type=int, default=20)

    approve = sub.add_parser("approve", help="approve a draft job for final render")
    approve.add_argument("job_id")

    story = sub.add_parser("story", help="run the story stage")
    story.add_argument("--job")
    story.add_argument("--topic")
    story.add_argument("--series")
    story.add_argument("--mode", choices=MODES, default="reel")
    story.add_argument("--quality", choices=QUALITIES)
    story.add_argument("--dry-run", action="store_true")
    story.add_argument("--force", action="store_true")
    story.add_argument("--lyrics-file", type=Path, help="song lyrics for motion-comic mode")

    voice = sub.add_parser("voice", help="run / export / import voice")
    voice.add_argument("action", nargs="?", default="run", choices=("run", "export", "import"))
    voice.add_argument("--job", required=True)
    voice.add_argument("--from", dest="src", type=Path)
    voice.add_argument("--provider", choices=("tts_kokoro", "tts_rv", "tts_basic", "tts_clone", "mock", "sung_vocals"))
    voice.add_argument("--profile")
    voice.add_argument("--quality", choices=QUALITIES)
    voice.add_argument("--dry-run", action="store_true")
    voice.add_argument("--force", action="store_true")

    visuals = sub.add_parser("visuals", help="run / export / import visuals")
    visuals.add_argument("action", nargs="?", default="run", choices=("run", "export", "import"))
    visuals.add_argument("--job", required=True)
    visuals.add_argument("--provider", choices=("kenburns", "wan", "ltx", "mock", "stock", "freestock", "short_video_maker", "pixlr", "higgsfield", "veo", "kling", "pollinations"))
    visuals.add_argument("--adapter", choices=("wan_hf",))
    visuals.add_argument("--from", dest="src", type=Path)
    visuals.add_argument("--quality", choices=QUALITIES)
    visuals.add_argument("--dry-run", action="store_true")
    visuals.add_argument("--force", action="store_true")

    avatar = sub.add_parser("avatar", help="run / export / import avatar")
    avatar.add_argument("action", nargs="?", default="run", choices=("run", "export", "import"))
    avatar.add_argument("--job", required=True)
    avatar.add_argument("--adapter", choices=("none", "captions_avatar", "lipsync_remote", "musetalk", "mock"))
    avatar.add_argument("--profile")
    avatar.add_argument("--from", dest="src", type=Path)
    avatar.add_argument("--quality", choices=QUALITIES)
    avatar.add_argument("--dry-run", action="store_true")
    avatar.add_argument("--force", action="store_true")

    assemble = sub.add_parser("assemble", help="assemble the reel on CPU")
    assemble.add_argument("--job", required=True)
    assemble.add_argument("--quality", choices=QUALITIES)
    assemble.add_argument("--dry-run", action="store_true")
    assemble.add_argument("--force", action="store_true")

    qa = sub.add_parser("qa", help="quality gate")
    qa.add_argument("--job", required=True)
    qa.add_argument("--fix", action="store_true")
    qa.add_argument("--quality", choices=QUALITIES)
    qa.add_argument("--dry-run", action="store_true")

    publish = sub.add_parser("publish", help="post an approved reel")
    publish.add_argument("action", nargs="?", default="post", choices=("post", "connect", "token-check", "token-refresh"))
    publish.add_argument("--job")
    publish.add_argument("--dry-run", action="store_true")
    publish.add_argument("--allow-live", action="store_true")

    schedule = sub.add_parser("schedule", help="local post queue")
    schedule_sub = schedule.add_subparsers(dest="sched_cmd", required=True)
    sched_add = schedule_sub.add_parser("add")
    sched_add.add_argument("--job", required=True)
    sched_add.add_argument("--at", required=True)
    analytics = sub.add_parser("analytics", help="insights and feedback")
    analytics_sub = analytics.add_subparsers(dest="analytics_cmd", required=True)
    analytics_sub.add_parser("fetch")
    analytics_report = analytics_sub.add_parser("report")
    analytics_report.add_argument("--days", type=int, default=30)
    analytics_insights = analytics_sub.add_parser("insights")
    analytics_insights.add_argument("--days", type=int, default=30)
    analytics_sub.add_parser("apply")

    plan = sub.add_parser("plan", help="7-day topic plan")
    plan.add_argument("--days", type=int, default=7)
    plan.add_argument("--series")

    schedule_sub.add_parser("list")
    sched_run = schedule_sub.add_parser("run")
    sched_run.add_argument("--dry-run", action="store_true")
    sched_run.add_argument("--allow-live", action="store_true")
    sched_cancel = schedule_sub.add_parser("cancel")
    sched_cancel.add_argument("row_id", type=int)

    sub.add_parser("doctor", help="check toolchain, configs, assets")
    return parser


def _job_args(p: argparse.ArgumentParser, topic_required: bool) -> None:
    p.add_argument("--topic", required=topic_required)
    p.add_argument("--series")
    p.add_argument("--mode", choices=MODES, default="reel")
    p.add_argument("--quality", choices=QUALITIES)
    p.add_argument("--clip", type=Path, help="long-form video/podcast to clip")
    p.add_argument("--lyrics-file", type=Path, help="song lyrics text for motion-comic lyric jobs")


def _create(cfg: Config, store: JobStore, args: argparse.Namespace) -> Job:
    series = args.series or cfg.default_series
    cfg.series_cfg(series)
    params: dict[str, object] = {}
    if getattr(args, "clip", None):
        params["clip"] = str(Path(args.clip).resolve())
    if getattr(args, "lyrics_file", None):
        params["lyrics_file"] = str(Path(args.lyrics_file).resolve())
    return store.create(args.topic, series, args.mode, args.quality or cfg.default_quality, params or None)


def _resolve_job(cfg: Config, store: JobStore, args: argparse.Namespace) -> Job:
    if args.job_id:
        try:
            return store.get(args.job_id)
        except KeyError:
            raise UsageError(f"no such job: {args.job_id}") from None
    if args.resume:
        job = store.latest(unfinished=True)
        if job is None:
            raise UsageError("no unfinished job to resume")
        return job
    if args.topic:
        return _create(cfg, store, args)
    raise UsageError("give JOB_ID, --topic, or --resume")


def _print_results(job: Job, status: str, results: list[StageResult]) -> None:
    print(f"job {job.id} status={status} dir={job.dir}")
    for r in results:
        detail = f"  {r.error}" if r.error else ""
        print(f"  {r.stage:<9} {r.status:<9} {r.seconds:6.2f}s{detail}")


def cmd_new(cfg: Config, store: JobStore, args: argparse.Namespace) -> int:
    job = _create(cfg, store, args)
    print(job.id)
    return 0


def cmd_run(cfg: Config, store: JobStore, args: argparse.Namespace) -> int:
    if args.stage and args.stage not in cfg.order:
        raise UsageError(f"--stage must be one of {cfg.order}")
    job = _resolve_job(cfg, store, args)
    quality = args.quality or job.quality
    # STUDIO_SINGLE_PASS=1: render final once and let QA judge the final itself (no draft render first).
    # Publishing still needs a QA PASS, so this skips a second render, not the quality gate.
    single_pass = os.environ.get("STUDIO_SINGLE_PASS") == "1"
    if quality == "final" and not args.dry_run and cfg.require_approval_for_final and not job.params.get("approved") and not single_pass:
        raise UsageError(f"{job.id}: approve draft before --quality final")
    opts = RunOptions(
        quality=quality,
        dry_run=args.dry_run,
        only_stage=args.stage,
        force=args.force,
        budget_gpu_min=args.budget,
        ai_mode=args.ai,
    )
    results = Runner(cfg, store).run(job, opts)
    _print_results(job, store.get(job.id).status, results)
    return 0 if all(r.status in OK_STATUSES for r in results) else 1


def cmd_auto(cfg: Config, store: JobStore, args: argparse.Namespace) -> int:
    from studio.auto import run_auto

    job = _resolve_job(cfg, store, args)
    results = run_auto(cfg, store, job, args.profile or "host", ai_mode=args.ai)
    _print_results(job, store.get(job.id).status, results)
    return 0 if all(r.status in OK_STATUSES or r.status == "skipped" for r in results) else 1


def cmd_status(cfg: Config, store: JobStore, args: argparse.Namespace) -> int:
    job = store.get(args.job_id) if args.job_id else store.latest(unfinished=False)
    if job is None:
        raise UsageError("no jobs yet")
    last = store.last_runs(job.id)
    print(f"job {job.id} status={job.status} series={job.series} mode={job.mode} topic={job.topic!r}")
    for name in cfg.order:
        r = last.get(name)
        if r is None:
            state = "disabled" if not cfg.stages[name].enabled else "pending"
            print(f"  {name:<9} {state}")
            continue
        flags = f"{r['quality']}{' dry' if r['dry_run'] else ''}"
        error = f"  {r['error']}" if r["error"] else ""
        print(f"  {name:<9} {r['status']:<9} {flags:<10} try={r['attempt']}{error}")
    return 0


def cmd_approve(cfg: Config, store: JobStore, args: argparse.Namespace) -> int:
    try:
        job = store.get(args.job_id)
    except KeyError:
        raise UsageError(f"no such job: {args.job_id}") from None
    report_path = job.dir / "report.json"
    if not report_path.is_file():
        raise UsageError("approve refused: no report.json")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    try:
        from studio.qa.approve import write_approval

        write_approval(job, report)
    except ValueError as exc:
        raise UsageError(str(exc)) from None
    store.approve(job.id)
    print(f"job {job.id} approved")
    return 0


def _run_named(cfg: Config, store: JobStore, args: argparse.Namespace, stage: str) -> int:
    if getattr(args, "job", None):
        try:
            job = store.get(args.job)
        except KeyError:
            raise UsageError(f"no such job: {args.job}") from None
    elif getattr(args, "topic", None):
        job = _create(cfg, store, args)
    else:
        raise UsageError("give --job or --topic")
    if getattr(args, "lyrics_file", None) and getattr(args, "job", None):
        job = store.set_params(job.id, lyrics_file=str(Path(args.lyrics_file).resolve()))
    if getattr(args, "profile", None):
        job = store.set_params(job.id, profile=args.profile)
    opts = RunOptions(
        quality=getattr(args, "quality", None) or job.quality,
        dry_run=bool(getattr(args, "dry_run", False)),
        only_stage=stage,
        force=bool(getattr(args, "force", False)),
        provider_override=getattr(args, "provider", None),
        ai_mode=args.ai,
    )
    results = Runner(cfg, store).run(job, opts)
    _print_results(job, store.get(job.id).status, results)
    return 0 if all(r.status in OK_STATUSES for r in results) else 1


def cmd_story(cfg: Config, store: JobStore, args: argparse.Namespace) -> int:
    return _run_named(cfg, store, args, "story")


def cmd_voice(cfg: Config, store: JobStore, args: argparse.Namespace) -> int:
    from studio.pipeline import FatalStageError
    from studio.voice.bundle import export_voice, import_voice

    if args.action == "run":
        return _run_named(cfg, store, args, "voice")
    try:
        job = store.get(args.job)
    except KeyError:
        raise UsageError(f"no such job: {args.job}") from None
    profile = args.profile or "host"
    try:
        if args.action == "export":
            print(export_voice(job, cfg, profile))
            return 0
        if not args.src:
            raise UsageError("voice import needs --from DIR")
        print(import_voice(job, args.src, cfg))
        return 0
    except FatalStageError as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 1


def cmd_visuals(cfg: Config, store: JobStore, args: argparse.Namespace) -> int:
    from studio.pipeline import FatalStageError, RunContext
    from studio.visuals.bundle import export_bundle, import_bundle

    try:
        job = store.get(args.job)
    except KeyError:
        raise UsageError(f"no such job: {args.job}") from None
    if args.action == "run":
        if args.adapter:
            args.provider = args.adapter
        return _run_named(cfg, store, args, "visuals")
    scfg = cfg.stages["visuals"]

    class _Noop:
        def run(self, *args: object, **kwargs: object) -> dict[str, str]:
            return {}

    ctx = RunContext(
        cfg=cfg,
        stage_cfg=scfg,
        provider=_Noop(),
        dry_run=bool(args.dry_run),
        quality=args.quality or job.quality,
        deadline=1e18,
        log=__import__("logging").getLogger("studio.visuals"),
    )
    try:
        if args.action == "export":
            root = export_bundle(job, ctx, model="wan")
            print(root)
            return 0
        if not args.src:
            raise UsageError("visuals import needs --from DIR")
        artifacts = import_bundle(job, args.src, ctx)
        print(artifacts["manifest"])
        return 0
    except FatalStageError as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 1


_AVATAR_ADAPTERS = {
    "none": "none",
    "captions_avatar": "captions_avatar",
    "lipsync_remote": "lipsync_remote",
    "musetalk": "musetalk",
    "mock": "mock_avatar",
}


def cmd_avatar(cfg: Config, store: JobStore, args: argparse.Namespace) -> int:
    from studio.avatar.bundle import export_avatar, import_avatar
    from studio.pipeline import FatalStageError, RunContext

    try:
        job = store.get(args.job)
    except KeyError:
        raise UsageError(f"no such job: {args.job}") from None
    if args.profile:
        job = store.set_params(job.id, profile=args.profile)
    if args.action == "run":
        if args.adapter:
            args.provider = _AVATAR_ADAPTERS[args.adapter]
        return _run_named(cfg, store, args, "avatar")

    class _Noop:
        def run(self, *args: object, **kwargs: object) -> dict[str, str]:
            return {}

    ctx = RunContext(
        cfg=cfg,
        stage_cfg=cfg.stages["avatar"],
        provider=_Noop(),
        dry_run=bool(args.dry_run),
        quality=args.quality or job.quality,
        deadline=1e18,
        log=__import__("logging").getLogger("studio.avatar"),
    )
    try:
        if args.action == "export":
            print(export_avatar(job, ctx, adapter=args.adapter or "lipsync_remote"))
            return 0
        if not args.src:
            raise UsageError("avatar import needs --from DIR")
        print(import_avatar(job, args.src, ctx)["meta"])
        return 0
    except FatalStageError as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 1


def cmd_assemble(cfg: Config, store: JobStore, args: argparse.Namespace) -> int:
    args.provider = "assemble_ffmpeg"
    return _run_named(cfg, store, args, "assemble")


def cmd_qa(cfg: Config, store: JobStore, args: argparse.Namespace) -> int:
    try:
        job = store.get(args.job)
    except KeyError:
        raise UsageError(f"no such job: {args.job}") from None
    if args.fix:
        job = store.set_params(job.id, qa_fix=True)
    args.provider = "qa_local"
    args.force = True
    rc = _run_named(cfg, store, args, "qa")
    store.set_params(job.id, qa_fix=False)
    report_path = job.dir / "report.json"
    if not report_path.is_file():
        return rc or 1
    report = json.loads(report_path.read_text(encoding="utf-8"))
    print(report["line"])
    return 0 if report.get("verdict") == "PASS" else 1


def cmd_publish(cfg: Config, store: JobStore, args: argparse.Namespace) -> int:
    from studio.publish.graph import GraphClient
    from studio.publish.limits import load_publish, publish_adapter
    from studio.publish.tokens import apply_refresh, load_env_file, token_check

    load_env_file(cfg.home / ".env")
    if args.action == "token-check":
        return token_check()
    if args.action == "connect":
        from studio.publish.connect import connect

        return connect(cfg)
    if args.action == "token-refresh":
        if load_publish(cfg).get("login") == "facebook":
            print("nothing to refresh: the Page token from `publish connect` has no expiry date")
            return 0
        client = GraphClient(load_publish(cfg), cfg.home / ".env")
        apply_refresh(cfg.home / ".env", client.refresh())
        return 0
    if not args.job:
        raise UsageError("publish post needs --job")
    try:
        job = store.get(args.job)
    except KeyError:
        raise UsageError(f"no such job: {args.job}") from None
    store.set_params(job.id, allow_live=bool(args.allow_live))
    args.provider = publish_adapter(load_publish(cfg))
    args.force = True
    return _run_named(cfg, store, args, "publish")


def cmd_schedule(cfg: Config, store: JobStore, args: argparse.Namespace) -> int:
    from studio.publish import schedule as sched

    try:
        if args.sched_cmd == "add":
            return sched.add(cfg, store, args.job, args.at)
        if args.sched_cmd == "list":
            return sched.listing(cfg)
        if args.sched_cmd == "run":
            return sched.run_due(cfg, store, dry_run=bool(args.dry_run), allow_live=bool(args.allow_live))
        return sched.cancel(cfg, args.row_id)
    except KeyError:
        raise UsageError(f"no such job: {args.job}") from None
    except ValueError as exc:
        raise UsageError(str(exc)) from None


def cmd_analytics(cfg: Config, store: JobStore, args: argparse.Namespace) -> int:
    import os

    from studio.analytics.fetch import fetch_due
    from studio.analytics.insights import build
    from studio.analytics.learned import apply as apply_learned
    from studio.analytics.report import render

    if args.analytics_cmd == "fetch":
        if os.environ.get("STUDIO_ANALYTICS_ADAPTER") == "mock":
            from adapters.insights_mock import holder

            client = holder.client
        else:
            from adapters.insights_graph import GraphInsights

            client = GraphInsights(cfg.home / ".env", cfg.configs_dir)
        print(fetch_due(cfg, client))
        return 0
    if args.analytics_cmd == "report":
        print(render(cfg, args.days))
        return 0
    if args.analytics_cmd == "insights":
        print(build(cfg, args.days))
        return 0
    print(apply_learned(cfg.configs_dir))
    return 0


def cmd_plan(cfg: Config, store: JobStore, args: argparse.Namespace) -> int:
    from studio.analytics.plan import build_plan

    print(build_plan(cfg, args.days, args.series))
    return 0


def cmd_list(cfg: Config, store: JobStore, args: argparse.Namespace) -> int:
    for job in store.list(args.limit):
        print(f"{job.id}  {job.status:<10} {job.series:<16} {job.topic}")
    return 0


COMMANDS: dict[str, Callable[[Config, JobStore, argparse.Namespace], int]] = {
    "new": cmd_new,
    "run": cmd_run,
    "auto": cmd_auto,
    "status": cmd_status,
    "list": cmd_list,
    "approve": cmd_approve,
    "story": cmd_story,
    "voice": cmd_voice,
    "visuals": cmd_visuals,
    "avatar": cmd_avatar,
    "assemble": cmd_assemble,
    "qa": cmd_qa,
    "publish": cmd_publish,
    "schedule": cmd_schedule,
    "analytics": cmd_analytics,
    "plan": cmd_plan,
}


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    setup_logging(args.log_level)
    if args.cmd == "doctor":
        from studio.doctor import doctor

        return doctor(args.configs)
    try:
        cfg = load_config(args.configs)
        from studio.publish.tokens import load_env_file

        load_env_file(cfg.home / ".env")
        store = JobStore(cfg.path("db"), cfg.path("jobs"))
        return COMMANDS[args.cmd](cfg, store, args)
    except (ConfigError, UsageError) as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
