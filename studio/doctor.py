from __future__ import annotations

import importlib.util
import os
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
        checks += _vendored_tools()
        checks += _myth_styles()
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


def _vendored_tools() -> list[Check]:
    """anidoodle, ManimGL and brag are optional insert sources: WARN when a piece is missing, never FAIL."""
    from adapters import anidoodle, brag, cinematic_film, clipwing_sfx, crawl4ai_pages, earshot_sfx, huashu_motion, lemo_opuscar, manimgl, reel_templates, vox_director

    out: list[Check] = []
    for label, probe in (("anidoodle", anidoodle.ENGINE / "tools" / "render.mjs"),
                         ("manimgl source", manimgl.SRC / "manimlib" / "__init__.py"),
                         ("brag skill", brag.SKILL / "SKILL.md"),
                         ("huashu-art-motion", huashu_motion.ENGINE / "render.py"),
                         ("lemo-opuscar styles", lemo_opuscar.LIB / "DIRECTOR.md"),
                         ("vox-director references", vox_director.SKILL / "references" / "beat-layer.md"),
                         ("cinematic-film engine", cinematic_film.SCRIPTS / "engine.py"),
                         ("reel templates (graph, map, stick)", reel_templates.KIT / "anim.py"),
                         ("crawl4ai (media research)", crawl4ai_pages.PYTHON),
                         ("earshot (SFX)", earshot_sfx.ENGINE / "pyproject.toml"),
                         ("Clipwing Real SFX skill", clipwing_sfx.SKILL / "SKILL.md"),
                         ("Clipwing CC0 UI pack", clipwing_sfx.MANIFEST),
                         ("heritage diorama bundle", cinematic_film.ROOT / "fx3d" / "dist" / "dioramas.js")):
        out.append(("OK", f"{label}: vendored") if probe.is_file() else ("WARN", f"{label}: not in vendor/ ({probe.name} missing)"))
    out.append(("OK", f"node: {shutil.which('node')}") if shutil.which("node") else ("WARN", "node: not on PATH (anidoodle, brag, hyperframes need it)"))
    out.append(("OK", f"uv: {shutil.which('uv')}") if shutil.which("uv") else ("WARN", "uv: not on PATH (huashu-art-motion runs through it)"))
    if os.environ.get("ATLASCLOUD_API_KEY"):
        out.append(("INFO", "ATLASCLOUD_API_KEY is set; vox-director cloud still needs vox_atlas_ok per job"))
    out.append(("OK", "manimgl: importable in its venv") if manimgl.available()
               else ("INFO", "manimgl: venv not set up (see adapters/manimgl.py); optional"))
    out.append(("OK", "cinematic-film: ready in its venv") if cinematic_film.available()
               else ("INFO", "cinematic-film: venv not set up (see adapters/cinematic_film.py); optional"))
    problems = earshot_sfx.missing()
    out.append(("OK", "earshot: CPU sound-effects generator ready") if not problems
               else ("INFO", f"earshot: {'; '.join(problems)} (optional)"))
    problems = clipwing_sfx.missing()
    out.append(("OK", "Clipwing SFX: project skill and CC0 UI cues ready") if not problems
               else ("INFO", f"Clipwing SFX: {'; '.join(problems)} (optional)"))
    out.extend(_review_tools())
    return out


def _review_tools() -> list[Check]:
    """Skill packs and QA helpers: three.js docs, shot-director, watch, rea-video, webapp-testing. WARN or INFO, never FAIL."""
    from adapters import claude_video, rea_video, shot_director, threejs_skills, webapp_testing

    out: list[Check] = []
    absent = [name for name in threejs_skills.SKILLS if not (threejs_skills.SKILLS_DIR / name / "SKILL.md").is_file()]
    out.append(("WARN", f"three.js skills missing: {absent}") if absent
               else ("OK", f"three.js skills: {len(threejs_skills.SKILLS)} installed (docs {threejs_skills.TARGET_RELEASE}, fx3d {threejs_skills.fx3d_version()})"))
    out.append(("OK", "shot-director skill: installed") if (shot_director.SKILL_DIR / "SKILL.md").is_file()
               else ("WARN", "shot-director skill: not in .agents/skills"))
    problems = claude_video.ready()
    out.append(("WARN", f"claude-video watch: {problems[0]}") if problems else ("OK", "claude-video watch: vendored (runs --engine local only)"))
    problems = rea_video.ready()
    out.append(("OK", "rea-video: ready") if not problems else ("INFO", f"rea-video: {'; '.join(problems)} (optional)"))
    problems = webapp_testing.ready()
    out.append(("OK", "webapp-testing: ready") if not problems else ("INFO", f"webapp-testing: {'; '.join(problems)} (optional)"))
    return out


def _myth_styles() -> list[Check]:
    """The seven mythology style skills: WARN when one is missing or its series/captions drifted, never FAIL."""
    from adapters import mythology_styles as myth

    out: list[Check] = []
    for style in myth.STYLES:
        try:
            parts = myth.sections(style)
            missing = [name for name in myth.SECTIONS if name not in parts]
            out.append(("WARN", f"myth style {style}: skill lacks {missing}") if missing else ("OK", f"myth style {style}: {len(myth.palette(style))} colours, {'-'.join(map(str, myth.bpm_range(style)))} BPM"))
        except (FileNotFoundError, ValueError) as exc:
            out.append(("WARN", f"myth style {style}: {exc}"))
    return out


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
