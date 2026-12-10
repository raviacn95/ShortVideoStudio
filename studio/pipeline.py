from __future__ import annotations

import importlib
import logging
import subprocess
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar

from adapters.base import Provider, load_provider
from studio.ai import ai_stage_provider, is_ai, plan_chain, resolve_mode
from studio.config import QUALITIES, Config, ConfigError, StageCfg
from studio.jobs import Job, JobStore
from studio.log import attach_file, detach

log = logging.getLogger("studio.pipeline")

Artifacts = dict[str, str]
QUALITY_RANK = {q: i for i, q in enumerate(QUALITIES)}
OK_STATUSES = ("done", "skipped", "disabled")
AI_CLIP_PROVIDERS = frozenset({"veo", "kling", "higgsfield", "pollinations"})


class FatalStageError(Exception):
    pass


def _hard_stop(error: str) -> bool:
    low = error.lower()
    return "not called" in low or "is missing" in low or "were not called" in low


@dataclass
class RunContext:
    cfg: Config
    stage_cfg: StageCfg
    provider: Provider
    dry_run: bool
    quality: str
    deadline: float
    log: logging.Logger
    ai_mode: str = "auto"

    def remaining_s(self) -> float:
        return max(0.0, self.deadline - time.monotonic())

    def run_cmd(self, cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        remaining = self.remaining_s()
        if remaining <= 0:
            raise TimeoutError(f"{self.stage_cfg.name}: deadline passed before {cmd[0]}")
        self.log.debug("cmd", extra={"cmd": cmd})
        return subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=remaining, **kwargs)


class Stage(ABC):
    name: ClassVar[str]
    quality_sensitive: ClassVar[bool] = True

    @abstractmethod
    def outputs(self, job: Job) -> list[Path]: ...

    def run(self, job: Job, ctx: RunContext) -> Artifacts:
        return ctx.provider.run(job, self, ctx)

    def missing(self, job: Job) -> list[Path]:
        return [p for p in self.outputs(job) if not p.is_file() or p.stat().st_size == 0]


def load_stage(name: str) -> Stage:
    return importlib.import_module(f"studio.{name}").Stage()


@dataclass(frozen=True)
class RunOptions:
    quality: str
    dry_run: bool = False
    only_stage: str | None = None
    force: bool = False
    budget_gpu_min: float | None = None
    provider_override: str | None = None
    ai_mode: str | None = None


@dataclass
class StageResult:
    stage: str
    status: str
    seconds: float = 0.0
    attempts: int = 0
    error: str | None = None
    artifacts: Artifacts = field(default_factory=dict)


class Runner:
    def __init__(self, cfg: Config, store: JobStore) -> None:
        self.cfg = cfg
        self.store = store

    def run(self, job: Job, opts: RunOptions) -> list[StageResult]:
        handler = attach_file(job.dir / "run.log")
        self.store.set_status(job.id, "running")
        log.info("run_start", extra={"job_id": job.id, "dry_run": opts.dry_run, "quality": opts.quality, "ai_mode": resolve_mode(self.cfg, opts.ai_mode)})
        try:
            results = self._run_stages(job, opts)
        except Exception:
            self.store.set_status(job.id, "failed")
            log.exception("run_crashed", extra={"job_id": job.id})
            raise
        finally:
            detach(handler)
        status = self._job_status(results, opts)
        self.store.set_status(job.id, status)
        log.info("run_end", extra={"job_id": job.id, "status": status})
        return results

    def _run_stages(self, job: Job, opts: RunOptions) -> list[StageResult]:
        results: list[StageResult] = []
        spent = 0.0
        for name in [opts.only_stage] if opts.only_stage else self.cfg.order:
            scfg = self.cfg.stages[name]
            stage = load_stage(name)
            if not self._stage_enabled(job, name, scfg):
                results.append(StageResult(name, "disabled"))
                continue
            if not opts.force and self._reusable(job, stage, opts):
                log.info("stage_skipped", extra={"job_id": job.id, "stage": name})
                results.append(StageResult(name, "skipped"))
                continue
            cost = 0.0 if opts.dry_run else scfg.gpu_minutes.get(opts.quality, 0.0)
            if opts.budget_gpu_min is not None and spent + cost > opts.budget_gpu_min:
                left = opts.budget_gpu_min - spent
                results.append(StageResult(name, "budget", error=f"needs {cost} GPU min, {left:g} left"))
                break
            result = self._execute(job, stage, scfg, opts, cost)
            results.append(result)
            if result.status != "done":
                break
            spent += cost
        return results

    def _reusable(self, job: Job, stage: Stage, opts: RunOptions) -> bool:
        last = self.store.last_runs(job.id).get(stage.name)
        if last is None or last["status"] != "done":
            return False
        if last["dry_run"] and not opts.dry_run:
            return False
        if stage.quality_sensitive and QUALITY_RANK[last["quality"]] < QUALITY_RANK[opts.quality]:
            return False
        return not stage.missing(job)

    def _execute(self, job: Job, stage: Stage, scfg: StageCfg, opts: RunOptions, cost: float) -> StageResult:
        mode = resolve_mode(self.cfg, opts.ai_mode)
        chain = self._chain(job, stage, scfg, opts, mode)
        # An explicit --provider or ai mode "on" means the caller asked for that provider:
        # a missing key stops the stage instead of silently swapping in a non-AI fallback.
        strict = mode == "on" or bool(opts.provider_override)
        started = time.monotonic()
        error = ""
        for index, provider_name in enumerate(chain):
            result = self._attempt(job, stage, scfg, opts, cost, provider_name, started, mode)
            if result.status == "done":
                return result
            if strict and _hard_stop(result.error or "") and index == 0:
                return result
            error = result.error or error
            if index + 1 < len(chain):
                log.warning("stage_fallback", extra={"job_id": job.id, "stage": stage.name, "from": provider_name, "to": chain[index + 1], "ai_mode": mode})
        return StageResult(stage.name, "failed", time.monotonic() - started, scfg.retries + 1, error)

    def _chain(self, job: Job, stage: Stage, scfg: StageCfg, opts: RunOptions, mode: str) -> list[str]:
        primary = self._provider_name(job, stage, scfg, opts)
        if opts.provider_override:
            if mode == "off" and is_ai(self.cfg, primary):
                raise ConfigError(f"--provider {primary} is an AI provider but ai mode is off")
            return [primary, *[n for n in self._clip_extras(stage, scfg, opts, primary) if n != primary]]
        if mode == "on" and not opts.dry_run:
            primary = ai_stage_provider(self.cfg, stage.name) or primary
        return plan_chain(self.cfg, stage.name, primary, mode, self._clip_extras(stage, scfg, opts, primary))

    @staticmethod
    def _clip_extras(stage: Stage, scfg: StageCfg, opts: RunOptions, primary: str) -> list[str]:
        if stage.name != "visuals" or opts.dry_run or primary not in AI_CLIP_PROVIDERS:
            return []
        return [str(n) for n in [*(scfg.options.get("ai_clips") or []), *(scfg.options.get("fallback") or [])]]

    def _attempt(self, job: Job, stage: Stage, scfg: StageCfg, opts: RunOptions, cost: float, provider_name: str, started: float, mode: str = "auto") -> StageResult:
        provider = load_provider(self.cfg.provider_spec(provider_name), scfg.options)
        attempts = scfg.retries + 1
        error = ""
        for attempt in range(1, attempts + 1):
            run_id = self.store.start_stage(job.id, stage.name, attempt, provider_name, opts.dry_run, opts.quality, cost)
            ctx = RunContext(
                cfg=self.cfg,
                stage_cfg=scfg,
                provider=provider,
                dry_run=opts.dry_run,
                quality=opts.quality,
                deadline=time.monotonic() + scfg.timeout_s,
                log=logging.getLogger(f"studio.{stage.name}"),
                ai_mode=mode,
            )
            extra = {"job_id": job.id, "stage": stage.name, "attempt": attempt, "provider": provider_name}
            try:
                artifacts = stage.run(job, ctx)
                if missing := stage.missing(job):
                    raise RuntimeError(f"missing outputs: {[p.relative_to(job.dir).as_posix() for p in missing]}")
            except (FatalStageError, NotImplementedError) as exc:
                error = f"{type(exc).__name__}: {exc}"
                self.store.finish_stage(run_id, "failed", error=error)
                log.error("stage_failed", extra={**extra, "error": error, "retryable": False})
                return StageResult(stage.name, "failed", time.monotonic() - started, attempt, error)
            except Exception as exc:
                error = f"{type(exc).__name__}: {exc}"
                self.store.finish_stage(run_id, "failed", error=error)
                if attempt < attempts:
                    delay = min(scfg.backoff_max_s, scfg.backoff_s * 2 ** (attempt - 1))
                    log.warning("stage_retry", extra={**extra, "error": error, "delay_s": delay})
                    time.sleep(delay)
                continue
            self.store.finish_stage(run_id, "done", artifacts=artifacts)
            self.store.mark_stale(job.id, self.cfg.downstream(stage.name))
            seconds = time.monotonic() - started
            log.info("stage_done", extra={**extra, "seconds": round(seconds, 3)})
            return StageResult(stage.name, "done", seconds, attempt, artifacts=artifacts)
        log.error("stage_failed", extra={"job_id": job.id, "stage": stage.name, "error": error, "retryable": True})
        return StageResult(stage.name, "failed", time.monotonic() - started, attempts, error)

    def _lyrics_stage(self, stage: str) -> dict[str, Any]:
        lp = self.cfg.pipeline.get("lyrics_pipeline") or {}
        if not lp.get("enabled"):
            return {}
        return (lp.get("stages") or {}).get(stage) or {}

    def _stage_enabled(self, job: Job, name: str, scfg: StageCfg) -> bool:
        if job.mode != "lyrics":
            return scfg.enabled
        override = self._lyrics_stage(name)
        if "enabled" in override:
            return bool(override["enabled"])
        return scfg.enabled

    def _provider_name(self, job: Job, stage: Stage, scfg: StageCfg, opts: RunOptions) -> str:
        if opts.provider_override:
            return opts.provider_override
        if job.mode == "lyrics":
            override = self._lyrics_stage(stage.name)
            if override.get("provider"):
                if opts.dry_run and override.get("dry_run_provider"):
                    return str(override["dry_run_provider"])
                return str(override["provider"])
        if opts.dry_run:
            return scfg.dry_run_provider
        lyrics = self.cfg.pipeline.get("lyrics") or {}
        if stage.name == "voice" and job.mode == "lyrics" and lyrics.get("provider"):
            return str(lyrics["provider"])
        by_series = scfg.options.get("series_providers") or {}  # e.g. voice: {desi_drama: tts_rv}
        return str(by_series.get(getattr(job, "series", None)) or scfg.provider)

    @staticmethod
    def _job_status(results: list[StageResult], opts: RunOptions) -> str:
        if any(r.status == "failed" for r in results):
            return "failed"
        if any(r.status == "budget" for r in results):
            return "paused"
        if opts.only_stage:
            return "partial"
        return "dry_run_ok" if opts.dry_run else "done"
