"""AI on/off switch for the pipeline.

Three modes, set by ``--ai`` on the CLI, else ``STUDIO_AI``, else ``pipeline.ai.mode``:

* ``auto`` (default) - use AI providers where configured and reachable; when one
  fails (no key, quota, Ollama down) fall back to the stage's non-AI providers.
* ``on``  - AI required: use ``ai.stages`` providers, Ollama must answer, and a
  missing key stops the stage instead of falling back.
* ``off`` - never call an AI model: AI providers are removed from every chain
  and the story stage writes from the local rubric templates.
"""
from __future__ import annotations

import os
from typing import Any

from studio.config import Config, ConfigError

AI_MODES = ("auto", "on", "off")
DEFAULT_MODE = "auto"
ENV_VAR = "STUDIO_AI"
# Used when pipeline.yaml has no ai.providers list.
DEFAULT_AI_PROVIDERS = frozenset({
    "veo", "kling", "higgsfield", "pollinations", "pixlr", "wan", "wan_hf", "ltx",
    "ipadapter", "tts_clone", "sung_vocals", "lipsync_remote", "musetalk",
})


def _section(cfg: Config) -> dict[str, Any]:
    return dict(cfg.pipeline.get("ai") or {})


def normalize_mode(value: str | None) -> str | None:
    if value is None or not str(value).strip():
        return None
    mode = str(value).strip().lower()
    if mode not in AI_MODES:
        raise ConfigError(f"ai mode must be one of {AI_MODES}, got {value!r}")
    return mode


def resolve_mode(cfg: Config, override: str | None = None) -> str:
    """CLI override > STUDIO_AI env > pipeline.ai.mode > auto."""
    for candidate in (override, os.environ.get(ENV_VAR), _section(cfg).get("mode")):
        mode = normalize_mode(candidate)
        if mode:
            return mode
    return DEFAULT_MODE


def ai_providers(cfg: Config) -> frozenset[str]:
    listed = _section(cfg).get("providers")
    if listed is None:
        return DEFAULT_AI_PROVIDERS
    return frozenset(str(name) for name in listed)


def is_ai(cfg: Config, provider: str) -> bool:
    return provider in ai_providers(cfg)


def ai_stage_provider(cfg: Config, stage: str) -> str | None:
    picked = (_section(cfg).get("stages") or {}).get(stage)
    return str(picked) if picked else None


def fallbacks(cfg: Config, stage: str) -> list[str]:
    raw = (_section(cfg).get("fallback") or {}).get(stage) or []
    return [str(name) for name in ([raw] if isinstance(raw, str) else raw)]


def uses_llm(mode: str, dry_run: bool) -> bool:
    """Whether the story stage may ask Ollama for lines and hook judging."""
    return mode != "off" and not dry_run


def plan_chain(cfg: Config, stage: str, primary: str, mode: str, extras: list[str] | None = None) -> list[str]:
    """Ordered providers to try for one stage under the given AI mode.

    ``primary`` is already resolved (the runner swaps in ``ai.stages`` for mode on).
    """
    if mode == "on":
        return _dedupe([primary, *(extras or [])])
    chain = _dedupe([primary, *(extras or []), *fallbacks(cfg, stage)])
    if mode == "off":
        chain = [name for name in chain if not is_ai(cfg, name)]
        if not chain:
            raise ConfigError(f"ai mode off: stage {stage} has no non-AI provider; set pipeline.ai.fallback.{stage}")
    return chain


def validate_ai(cfg: Config) -> list[str]:
    errors: list[str] = []
    section = _section(cfg)
    if not section:
        return errors
    try:
        normalize_mode(section.get("mode"))
    except ConfigError as exc:
        errors.append(f"pipeline.ai.mode: {exc}")
    known = set(cfg.pipeline.get("providers") or {})
    for stage, name in (section.get("stages") or {}).items():
        if name and str(name) not in known:
            errors.append(f"pipeline.ai.stages.{stage}: unknown provider {name}")
    for stage in section.get("fallback") or {}:
        for name in fallbacks(cfg, stage):
            if name not in known:
                errors.append(f"pipeline.ai.fallback.{stage}: unknown provider {name}")
            elif is_ai(cfg, name):
                errors.append(f"pipeline.ai.fallback.{stage}: {name} is an AI provider")
    return errors


def _dedupe(names: list[str]) -> list[str]:
    out: list[str] = []
    for name in names:
        if name and name not in out:
            out.append(name)
    return out
