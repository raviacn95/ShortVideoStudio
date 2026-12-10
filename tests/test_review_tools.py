from __future__ import annotations

import filecmp
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from adapters import claude_video, rea_video, shot_director, threejs_skills, webapp_testing
from studio.config import load_config, validate

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / ".agents" / "skills"
PROVIDERS = {
    "threejs_skills": (threejs_skills, "CloudAI-X/threejs-skills"),
    "claude_video": (claude_video, "bradautomates/claude-video"),
    "rea_video": (rea_video, "JuneYaooo/rea-video"),
    "shot_director": (shot_director, "AustinZ21/cinematic-skills"),
    "webapp_testing": (webapp_testing, "anthropics/skills"),
}
GOOD_TABLE = "\n".join([
    "| " + " | ".join(shot_director.columns()) + " |",
    "|---|---|---|---|---|---|---|---|---|---|",
    "| 1 | 0:00 | Hook: the ghat at dusk | wide · eye · 24mm | lamps flicker | crane up, slow | lamps → sun | scale: a boat | beat 1 | 3 |",
    "| 2 | 0:03 | Reveal the offering | close · low · 85mm | hands lift a tray | tilt up | tray → sun | still water | bar line | 3 |",
])


def _same_tree(source: Path, installed: Path) -> list[str]:
    """Files in `source` that are missing or different in `installed` (extra installed files are allowed)."""
    diff = filecmp.dircmp(source, installed)
    bad = [str(source / name) for name in diff.left_only + diff.diff_files]
    for sub in diff.common_dirs:
        bad += _same_tree(source / sub, installed / sub)
    return [b for b in bad if "__pycache__" not in b]


def _vendor(path: Path) -> Path:
    if not path.is_dir():
        pytest.skip(f"{path} not cloned (vendor/ is gitignored)")
    return path


def test_threejs_skills_are_installed_verbatim() -> None:
    assert len(threejs_skills.SKILLS) == 13
    source = _vendor(ROOT / "vendor" / "threejs-skills" / "skills")
    assert sorted(p.name for p in source.iterdir()) == sorted(threejs_skills.SKILLS)
    for name in threejs_skills.SKILLS:
        assert _same_tree(source / name, SKILLS / name) == []
        assert threejs_skills.description(name)


def test_other_skill_packs_are_installed_verbatim_and_watch_is_untouched() -> None:
    pairs = {"shot-director": ROOT / "vendor/cinematic-skills/skills/shot-director",
             "webapp-testing": ROOT / "vendor/anthropic-skills/skills/webapp-testing",
             "rea-video": ROOT / "vendor/rea-video/skills/rea-video",
             "claude-video-watch": ROOT / "vendor/claude-video/skills/watch"}
    for name, source in pairs.items():
        assert _same_tree(_vendor(source), SKILLS / name) == [], name
    assert (SKILLS / "shot-director" / "NOTICE.md").is_file() and (SKILLS / "rea-video" / "NOTICE").is_file()
    assert (SKILLS / "webapp-testing" / "LICENSE.txt").is_file()
    original = (SKILLS / "claude-video-watch" / "SKILL.md").read_text(encoding="utf-8")
    adapted = (SKILLS / "watch" / "SKILL.md").read_text(encoding="utf-8")
    assert original != adapted and (SKILLS / "watch" / "references" / "analysis-template.md").is_file()


def test_every_provider_is_registered_with_the_same_pin_everywhere() -> None:
    cfg = load_config()
    errors, warnings = validate(cfg)
    assert errors == [] and [w for w in warnings if any(r in w for _, r in PROVIDERS.values())] == []
    repos = {entry["repo"]: entry for entry in cfg.repos["repos"]} if isinstance(cfg.repos, dict) else {}
    licenses = (ROOT / "vendor" / "LICENSES.md").read_text(encoding="utf-8-sig")
    for provider, (module, repo) in PROVIDERS.items():
        entry = cfg.pipeline["providers"][provider]
        assert entry["repo"] == repo and entry["commit"] == module.PIN and entry["runner"] == "local"
        assert module.PIN in licenses
        if repos:
            assert repos[repo]["pin"] == module.PIN and repos[repo]["commercial"] == "yes"


@pytest.mark.parametrize("provider", sorted(PROVIDERS))
def test_dry_run_only_records_the_pin(provider: str) -> None:
    module = PROVIDERS[provider][0]
    cls = {"threejs_skills": "ThreeJsSkills", "claude_video": "ClaudeVideo", "rea_video": "ReaVideo",
           "shot_director": "ShotDirector", "webapp_testing": "WebappTesting"}[provider]
    job = SimpleNamespace(params={"three_task": "x", "watch_source": "y", "rea_video": "z", "shot_brief": True,
                                  "webapp_script": "s", "webapp_server": "c"}, dir=Path("."), topic="t")
    assert getattr(module, cls)().run(job, None, SimpleNamespace(dry_run=True)) == {provider: module.PIN}
    idle = SimpleNamespace(params={}, dir=Path("."), topic="t")
    assert getattr(module, cls)().run(idle, None, SimpleNamespace(dry_run=False)) == {provider: module.PIN}


def test_threejs_lookup_finds_the_right_doc_and_writes_a_brief(tmp_path: Path) -> None:
    assert threejs_skills.find("custom GLSL fragment shader uniforms")[0] == "threejs-shaders"
    assert "threejs-postprocessing" in threejs_skills.find("bloom postprocessing effects", 5)
    assert threejs_skills.find("zzzz qqqq") == []
    with pytest.raises(KeyError):
        threejs_skills.skill_path("threejs-nope")
    assert threejs_skills.fx3d_version() is None or threejs_skills.fx3d_version().startswith("^0.")
    text = threejs_skills.write_brief(tmp_path, "glowing shader sun").read_text(encoding="utf-8")
    assert "threejs-shaders" in text and threejs_skills.TARGET_RELEASE in text and threejs_skills.CREDIT in text
    assert "threejs-fundamentals" in threejs_skills.write_brief(tmp_path / "b", "zzzz").read_text(encoding="utf-8")
    job = SimpleNamespace(params={"three_task": "orbit controls"}, dir=tmp_path / "j", topic="t")
    assert _run_threejs(job) == {"threejs_skills": threejs_skills.BRIEF}


def _run_threejs(job: SimpleNamespace) -> dict[str, str]:
    return threejs_skills.ThreeJsSkills().run(job, None, SimpleNamespace(dry_run=False))


def test_shot_director_reads_its_table_and_lints_a_plan(tmp_path: Path) -> None:
    assert len(shot_director.columns()) == 10 and shot_director.columns()[0] == "#"
    assert "references/review.md" in shot_director.references() and len(shot_director.references()) == 8
    assert shot_director.beat_seconds(120) == 0.5 and shot_director.bar_seconds(120) == 2.0
    rows = shot_director.parse_table(GOOD_TABLE)
    assert len(rows) == 2 and rows[0]["Dur"] == "3"
    assert shot_director.review(rows) == []
    bad = [dict(rows[0], **{"Beat / purpose": "", "Move (type, direction, speed)": "pan left", "Start → end frame": "wide",
                            "Holds": "", "Start → end frame": "black"})]
    notes = shot_director.review(bad)
    assert any("no purpose" in n for n in notes) and any("narrow in 9:16" in n for n in notes)
    assert any("not sealed" in n for n in notes) and any("scale reference" in n for n in notes)
    assert any("never black" in n for n in notes)
    assert not any("narrow" in n for n in shot_director.review(bad, ratio="16:9"))


def test_shot_director_brief(tmp_path: Path) -> None:
    text = shot_director.write_brief(tmp_path, "Chhath", duration_s=32, bpm=80).read_text(encoding="utf-8")
    assert "0.750 s" in text and "3.000 s" in text and "frame 0 is the poster" in text
    assert text.count("|") >= 22 and shot_director.CREDIT in text


def test_claude_video_command_is_always_local_and_env_drops_cloud_keys(tmp_path: Path) -> None:
    cmd = claude_video.watch_command("clip.mp4", tmp_path, max_frames=12, start="0:05", end="0:20")
    assert cmd[cmd.index("--engine") + 1] == "local" and "--no-whisper" in cmd and "gemini" not in " ".join(cmd).lower()
    assert cmd[cmd.index("--max-frames") + 1] == "12" and "--start" in cmd and "--end" in cmd
    spoken = claude_video.watch_command("clip.mp4", tmp_path, transcribe=True)
    assert spoken[spoken.index("--whisper") + 1] == "whisperx" and "--no-whisper" not in spoken
    with pytest.raises(ValueError):
        claude_video.watch_command("clip.mp4", tmp_path, detail="max")
    env = claude_video.clean_env({"PATH": "p", "GEMINI_API_KEY": "k", "GROQ_API_KEY": "k", "OPENAI_API_KEY": "k"})
    assert env == {"PATH": "p"}


def test_claude_video_watch_runs_through_clean_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, object] = {}

    def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        seen.update(cmd=cmd, env=kwargs["env"])
        return subprocess.CompletedProcess(cmd, 0, stdout="# watch: video report\n", stderr="")

    monkeypatch.setenv("GEMINI_API_KEY", "secret")
    monkeypatch.setattr(claude_video.subprocess, "run", fake_run)
    report = claude_video.watch("clip.mp4", tmp_path / "w")
    assert report.read_text(encoding="utf-8").startswith("# watch")
    assert "GEMINI_API_KEY" not in seen["env"] and "--engine" in seen["cmd"]
    monkeypatch.setattr(claude_video.subprocess, "run", lambda cmd, **kw: subprocess.CompletedProcess(cmd, 2, stdout="", stderr="boom"))
    with pytest.raises(RuntimeError, match="boom"):
        claude_video.watch("clip.mp4", tmp_path / "w2")


def test_rea_video_keeps_downloads_and_vlm_off_unless_the_job_says_yes(tmp_path: Path) -> None:
    video = tmp_path / "v.mp4"
    lean = rea_video.decompose_command(video, tmp_path / "o")
    assert lean[lean.index("--lang") + 1] == "en" and "--no-vlm" in lean and "--vlm" not in lean
    assert all(flag in lean for flag in rea_video.MODEL_FLAGS + rea_video.LEAN_FLAGS)
    models = rea_video.decompose_command(video, tmp_path / "o", models_ok=True)
    assert not any(flag in models for flag in rea_video.MODEL_FLAGS)
    vlm = rea_video.decompose_command(video, tmp_path / "o", vlm_ok=True, lang="zh")
    assert "--vlm" in vlm and "--no-vlm" not in vlm and vlm[vlm.index("--lang") + 1] == "zh"
    with pytest.raises(ValueError):
        rea_video.decompose_command(video, tmp_path, lang="fr")


def test_rea_video_reports_missing_dependencies_instead_of_running(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rea_video, "missing_modules", lambda: ["videomd", "cv2"])
    problems = rea_video.ready()
    assert any("pip install videomd opencv-python-headless" in p for p in problems)
    with pytest.raises(FileNotFoundError, match="pip install"):
        rea_video.decompose(tmp_path / "v.mp4", tmp_path / "o")
    monkeypatch.setattr(rea_video, "ready", lambda: [])
    with pytest.raises(FileNotFoundError, match="video not found"):
        rea_video.decompose(tmp_path / "missing.mp4", tmp_path / "o")


def test_webapp_testing_builds_the_with_server_command_and_stays_local(tmp_path: Path) -> None:
    cmd = webapp_testing.with_server_command([("npm run dev", 5173), ("python api.py", 3000)], tmp_path / "t.py", ["--fast"])
    assert cmd.count("--server") == 2 and cmd.count("--port") == 2 and cmd.index("--") > cmd.index("3000")
    assert cmd[-1] == "--fast" and cmd[1].endswith("with_server.py")
    for bad in ([], [("", 80)], [("x", 0)], [("x", 70000)]):
        with pytest.raises(ValueError):
            webapp_testing.with_server_command(bad, tmp_path / "t.py")
    assert webapp_testing.localhost_only("http://localhost:5173/x") and webapp_testing.localhost_only("http://127.0.0.1:3000")
    assert webapp_testing.localhost_only("http://app.localhost:80")
    for remote in ("https://example.com", "http://localhost.evil.com", "http://10.0.0.5"):
        with pytest.raises(ValueError):
            webapp_testing.localhost_only(remote)


def test_webapp_testing_run_reports_failures_and_missing_playwright(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(webapp_testing.importlib.util, "find_spec", lambda name: None)
    assert any("playwright" in p for p in webapp_testing.ready())
    with pytest.raises(FileNotFoundError):
        webapp_testing.run_test([("x", 80)], tmp_path / "t.py")
    monkeypatch.setattr(webapp_testing, "ready", lambda: [])
    monkeypatch.setattr(webapp_testing.subprocess, "run", lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1, stdout="", stderr="no server"))
    with pytest.raises(RuntimeError, match="no server"):
        webapp_testing.run_test([("x", 80)], tmp_path / "t.py")
    monkeypatch.setattr(webapp_testing.subprocess, "run", lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, stdout="ok", stderr=""))
    assert webapp_testing.run_test([("x", 80)], tmp_path / "t.py") == "ok"
