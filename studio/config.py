from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, TypeVar

import yaml

STAGES = ("story", "voice", "visuals", "avatar", "assemble", "qa", "publish")
QUALITIES = ("draft", "final")
COMMERCIAL = ("yes", "copyleft", "review", "no")
USES = ("candidate", "reference", "skip")
_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
_SERIES_KEYS = ("niche", "audience", "goal", "tone", "structure", "bible", "disclosure")
T = TypeVar("T")


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class StageCfg:
    name: str
    enabled: bool
    provider: str
    dry_run_provider: str
    timeout_s: float
    retries: int
    backoff_s: float
    backoff_max_s: float
    gpu_minutes: dict[str, float]
    options: dict[str, Any]


@dataclass(frozen=True)
class Config:
    home: Path
    configs_dir: Path
    brand: dict[str, Any]
    series: dict[str, Any]
    pipeline: dict[str, Any]
    repos: list[dict[str, Any]]
    stages: dict[str, StageCfg]

    @property
    def root(self) -> Path:
        return self.configs_dir.parent

    @property
    def order(self) -> list[str]:
        return list(self.pipeline["order"])

    @property
    def default_quality(self) -> str:
        return str(self.pipeline["defaults"]["quality"])

    @property
    def default_series(self) -> str:
        return str(self.series["default_series"])

    @property
    def require_approval_for_final(self) -> bool:
        return bool(self.pipeline["defaults"].get("require_approval_for_final", True))

    def path(self, key: str) -> Path:
        return (self.home / self.pipeline["paths"][key]).resolve()

    def asset(self, rel: str) -> Path:
        return (self.root / rel).resolve()

    def series_cfg(self, series_id: str | None = None) -> dict[str, Any]:
        sid = series_id or self.default_series
        try:
            return self.series["series"][sid]
        except KeyError:
            raise ConfigError(f"unknown series: {sid}") from None

    def provider_spec(self, name: str) -> dict[str, Any]:
        spec = (self.pipeline.get("providers") or {}).get(name)
        if not spec:
            raise ConfigError(f"unknown provider: {name}")
        return spec

    def provider_runner(self, name: str) -> str:
        spec = (self.pipeline.get("providers") or {}).get(name) or {}
        if spec.get("runner"):
            return str(spec["runner"])
        mapped = ((self.pipeline.get("runner") or {}).get("providers") or {}).get(name)
        return str(mapped or "local")

    def downstream(self, stage: str) -> list[str]:
        order = self.order
        return order[order.index(stage) + 1 :]


def default_configs_dir() -> Path:
    env = os.environ.get("STUDIO_CONFIGS")
    if env:
        return Path(env).resolve()
    cwd = Path.cwd() / "configs"
    if (cwd / "pipeline.yaml").exists():
        return cwd.resolve()
    return Path(__file__).resolve().parent.parent / "configs"


def load_config(configs_dir: Path | None = None, *, strict: bool = True) -> Config:
    cdir = (configs_dir or default_configs_dir()).resolve()
    home = Path(os.environ.get("STUDIO_HOME") or cdir.parent).resolve()
    raw = {name: _read_yaml(cdir / f"{name}.yaml") for name in ("brand", "series", "pipeline", "repos")}
    cfg = Config(
        home=home,
        configs_dir=cdir,
        brand=raw["brand"],
        series=raw["series"],
        pipeline=raw["pipeline"],
        repos=[_normalize_repo(r) for r in raw["repos"].get("repos") or []],
        stages=_stage_cfgs(raw["pipeline"]),
    )
    if strict:
        errors, _ = validate(cfg)
        if errors:
            raise ConfigError("; ".join(errors))
    return cfg


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise ConfigError(f"missing config: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ConfigError(f"{path.name}: top level must be a mapping")
    return data


def _normalize_repo(entry: dict[str, Any]) -> dict[str, Any]:
    out = dict(entry)
    if isinstance(out.get("commercial"), bool):
        out["commercial"] = "yes" if out["commercial"] else "no"
    out.setdefault("verified", True)
    return out


def _opt(raw: dict[str, Any], defaults: dict[str, Any], key: str, cast: Callable[[Any], T]) -> T:
    if key in raw:
        return cast(raw[key])
    if key in defaults:
        return cast(defaults[key])
    raise ConfigError(f"pipeline.defaults.{key} is required")


def _stage_cfgs(pipeline: dict[str, Any]) -> dict[str, StageCfg]:
    defaults = pipeline.get("defaults") or {}
    stages: dict[str, StageCfg] = {}
    for name, raw in (pipeline.get("stages") or {}).items():
        raw = raw or {}
        provider = raw.get("provider")
        if not provider:
            raise ConfigError(f"pipeline.stages.{name}.provider is required")
        stages[name] = StageCfg(
            name=name,
            enabled=bool(raw.get("enabled", True)),
            provider=provider,
            dry_run_provider=str(raw.get("dry_run_provider") or defaults.get("dry_run_provider") or provider),
            timeout_s=_opt(raw, defaults, "timeout_s", float),
            retries=_opt(raw, defaults, "retries", int),
            backoff_s=_opt(raw, defaults, "backoff_s", float),
            backoff_max_s=_opt(raw, defaults, "backoff_max_s", float),
            gpu_minutes={k: float(v) for k, v in (raw.get("gpu_minutes") or {}).items()},
            options=dict(raw.get("options") or {}),
        )
    return stages


def validate(cfg: Config) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    _check_pipeline(cfg, errors)
    _check_brand(cfg.brand, errors)
    _check_series(cfg.series, errors)
    _check_repos(cfg, errors, warnings)
    from studio.ai import validate_ai

    errors += validate_ai(cfg)
    return errors, warnings


def _check_pipeline(cfg: Config, errors: list[str]) -> None:
    p = cfg.pipeline
    order = p.get("order") or []
    if len(set(order)) != len(order):
        errors.append("pipeline.order has duplicates")
    for name in order:
        if name not in STAGES:
            errors.append(f"pipeline.order: unknown stage {name}")
        elif name not in cfg.stages:
            errors.append(f"pipeline.stages.{name} missing")
    providers = p.get("providers") or {}
    for pname, spec in providers.items():
        runner = str((spec or {}).get("runner") or "local")
        if runner not in ("local", "remote"):
            errors.append(f"providers.{pname}.runner must be local or remote")
    for s in cfg.stages.values():
        for prov in {s.provider, s.dry_run_provider}:
            if ":" not in str((providers.get(prov) or {}).get("class", "")):
                errors.append(f"stage {s.name}: providers.{prov}.class must be 'module:Class'")
        if not set(s.gpu_minutes) <= set(QUALITIES):
            errors.append(f"stage {s.name}: gpu_minutes keys must be {QUALITIES}")
    if (p.get("defaults") or {}).get("quality") not in QUALITIES:
        errors.append("pipeline.defaults.quality must be draft or final")
    for key in ("jobs", "db", "consents"):
        if key not in (p.get("paths") or {}):
            errors.append(f"pipeline.paths.{key} missing")
    final = (p.get("render") or {}).get("final") or {}
    if (final.get("width"), final.get("height"), final.get("fps")) != (1080, 1920, 30):
        errors.append("pipeline.render.final must be 1080x1920 @ 30fps")


def _check_brand(b: dict[str, Any], errors: list[str]) -> None:
    palette = b.get("palette") or []
    if not 1 <= len(palette) <= 4 or not all(_HEX.match(str(c)) for c in palette):
        errors.append("brand.palette: 1-4 colours as #RRGGBB")
    fonts = b.get("fonts") or {}
    if len(fonts) != 2 or not all(isinstance(f, dict) and f.get("family") for f in fonts.values()):
        errors.append("brand.fonts: exactly 2 fonts, each with family")
    cap = b.get("captions") or {}
    if cap.get("font") not in fonts:
        errors.append("brand.captions.font must name one of brand.fonts")
    if cap.get("max_lines") not in (1, 2):
        errors.append("brand.captions.max_lines must be 1 or 2")
    if not 2 <= int(cap.get("words_min", 0)) <= int(cap.get("words_max", 0)) <= 5:
        errors.append("brand.captions: 2 <= words_min <= words_max <= 5")
    safe = b.get("safe_zone") or {}
    if safe.get("top", 0) < 150 or safe.get("bottom", 0) < 150 or safe.get("sides", 0) < 60:
        errors.append("brand.safe_zone: top/bottom >= 150, sides >= 60")


def _check_series(s: dict[str, Any], errors: list[str]) -> None:
    all_series = s.get("series") or {}
    if s.get("default_series") not in all_series:
        errors.append("series.default_series must name a series")
    for sid, ser in all_series.items():
        missing = [k for k in _SERIES_KEYS if not ser.get(k)]
        if missing:
            errors.append(f"series.{sid} missing: {', '.join(missing)}")
            continue
        st = ser["structure"]
        if not 15 <= st.get("min_s", 0) < st.get("max_s", 0) <= 60:
            errors.append(f"series.{sid}.structure: 15 <= min_s < max_s <= 60")
        if not 1.2 <= st.get("scene_min_s", 0) < st.get("scene_max_s", 0) <= 4.0:
            errors.append(f"series.{sid}.structure: 1.2 <= scene_min_s < scene_max_s <= 4.0")
        if not 0 < st.get("hook_max_words", 0) < 12:
            errors.append(f"series.{sid}.structure.hook_max_words must be < 12")
        from studio.story.templates import TEMPLATES

        if str(ser.get("template") or "coach") not in TEMPLATES:
            errors.append(f"series.{sid}.template must be one of {sorted(TEMPLATES)}")
        look = ser["bible"].get("look") or {}
        if not (look.get("style_prompt") and look.get("negative_prompt") and isinstance(look.get("seed"), int)):
            errors.append(f"series.{sid}.bible.look needs style_prompt, negative_prompt, int seed")


def _check_repos(cfg: Config, errors: list[str], warnings: list[str]) -> None:
    by_name: dict[str, dict[str, Any]] = {}
    for r in cfg.repos:
        name = str(r.get("repo", ""))
        if name.count("/") != 1:
            errors.append(f"repos: bad repo id {name!r}")
            continue
        if name.lower() in by_name:
            errors.append(f"repos: duplicate {name}")
        by_name[name.lower()] = r
        if r.get("commercial") not in COMMERCIAL:
            errors.append(f"repos {name}: commercial must be one of {COMMERCIAL}")
        if r.get("use") not in USES:
            errors.append(f"repos {name}: use must be one of {USES}")
    monetized = any(ser.get("monetized") for ser in (cfg.series.get("series") or {}).values())
    for pname, spec in (cfg.pipeline.get("providers") or {}).items():
        repo = (spec or {}).get("repo")
        if not repo:
            continue
        entry = by_name.get(str(repo).lower())
        if entry is None:
            errors.append(f"providers.{pname}: {repo} not in repos.yaml")
            continue
        if entry["use"] == "skip":
            errors.append(f"providers.{pname}: {repo} is marked skip in repos.yaml")
        if monetized and entry["commercial"] == "no":
            errors.append(f"providers.{pname}: {repo} is not licensed for commercial use")
        elif entry["commercial"] == "review":
            warnings.append(f"providers.{pname}: review license terms of {repo}")
        if not entry.get("verified"):
            warnings.append(f"providers.{pname}: license of {repo} not verified")
