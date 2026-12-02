from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path

from studio.config import Config, ConfigError, load_config, validate

Check = tuple[str, str]


def doctor(configs_dir: Path | None) -> int:
    checks: list[Check] = [_python()]
    checks += [_tool(t) for t in ("ffmpeg", "ffprobe")]
    checks.append(_torch())
    try:
        cfg = load_config(configs_dir, strict=False)
    except ConfigError as exc:
        checks.append(("FAIL", f"config: {exc}"))
    else:
        errors, warnings = validate(cfg)
        checks += [("FAIL", e) for e in errors] + [("WARN", w) for w in warnings]
        if not errors:
            checks.append(("OK", f"configs valid: {cfg.configs_dir}"))
        checks += _assets(cfg)
        checks += _placement(cfg)
        checks.append(_clone_smoke())
    for level, msg in checks:
        print(f"{level:<5}{msg}")
    return 1 if any(level == "FAIL" for level, _ in checks) else 0


def _python() -> Check:
    ok = sys.version_info >= (3, 11)
    return ("OK" if ok else "FAIL", f"python {sys.version.split()[0]} (need >= 3.11)")


def _tool(name: str) -> Check:
    found = shutil.which(name)
    return ("OK" if found else "FAIL", f"{name}: {found or 'not on PATH'}")


def _torch() -> Check:
    if "torch" in sys.modules:
        return ("WARN", "torch already imported in this process; keep it out of local CLI")
    if importlib.util.find_spec("torch") is None:
        return ("OK", "torch not installed locally (expected)")
    return ("WARN", "torch is installed locally; do not use it in studio CLI")


def _clone_smoke() -> Check:
    from adapters.tts_clone import cpu_smoke

    ok, seconds, detail = cpu_smoke()
    if ok:
        return ("WARN", f"OpenVoice CPU imports ok in {seconds:.3f}s — still remote-only without a GPU")
    return ("INFO", f"tts_clone remote-only; CPU smoke {seconds:.3f}s ({detail})")


def _placement(cfg: Config) -> list[Check]:
    runner = cfg.pipeline.get("runner") or {}
    out: list[Check] = [("INFO", f"runner.default={runner.get('default', 'local')} remote={runner.get('kind', 'colab')}")]
    for name, scfg in cfg.stages.items():
        live = cfg.provider_runner(scfg.provider)
        dry = cfg.provider_runner(scfg.dry_run_provider)
        out.append(("INFO", f"stage {name}: {scfg.provider}={live}  dry-run {scfg.dry_run_provider}={dry}"))
    for pname in cfg.pipeline.get("providers") or {}:
        out.append(("INFO", f"provider {pname}={cfg.provider_runner(pname)}"))
    return out


def _assets(cfg: Config) -> list[Check]:
    brand = cfg.brand
    files = [f.get("file") for f in (brand.get("fonts") or {}).values()]
    files += [brand.get("logo"), (brand.get("music") or {}).get("manifest")]
    out: list[Check] = [("WARN", f"asset missing: {rel}") for rel in filter(None, files) if not cfg.asset(rel).exists()]
    consents = cfg.path("consents")
    if not consents.is_dir():
        out.append(("WARN", f"consents dir missing: {consents}"))
    return out
