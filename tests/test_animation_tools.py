from __future__ import annotations

import ast
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from adapters import anidoodle, brag, huashu_motion, lemo_opuscar, manimgl, vox_director
from studio.assemble.licenses import license_problem
from studio.config import load_config, validate

PROVIDERS = {"anidoodle": anidoodle.PIN, "manimgl": manimgl.PIN, "brag": brag.PIN,
             "huashu_motion": huashu_motion.PIN, "lemo_opuscar": lemo_opuscar.PIN, "vox_director": vox_director.PIN}


def _dry_ctx() -> SimpleNamespace:
    return SimpleNamespace(dry_run=True, quality="draft")


def _job(tmp_path: Path, **params: str) -> SimpleNamespace:
    return SimpleNamespace(params=params, dir=tmp_path)


def test_providers_are_configured_pinned_and_license_clean() -> None:
    cfg = load_config()
    errors, warnings = validate(cfg)
    assert errors == []
    providers = cfg.pipeline["providers"]
    for name, pin in PROVIDERS.items():
        assert providers[name]["commit"] == pin
        flagged = [w for w in warnings if f"providers.{name}" in w]
        # lemo-opuscar is the one review-license tool: its warning is expected and must stay visible.
        assert flagged == ([f"providers.{name}: review license terms of lemomo-ai/lemo-opuscar"] if name == "lemo_opuscar" else [])
    repos = {r["repo"]: r for r in cfg.repos}
    for repo in ("alexgreensh/anidoodle", "3b1b/manim", "latent-spaces/brag", "alchaincyf/huashu-art-motion",
                 "lemomo-ai/lemo-opuscar", "Alisa0808/vox-director"):
        assert repos[repo]["commercial"] == ("review" if repo.startswith("lemomo") else "yes")
        assert repos[repo]["verified"] is True and repos[repo]["use"] == "candidate"
    assert len([r for r in cfg.repos if r["repo"].lower() == "alisa0808/vox-director"]) == 1


@pytest.mark.parametrize(("cls", "key", "pin"), [
    (anidoodle.Anidoodle, "anidoodle", anidoodle.PIN),
    (manimgl.ManimGL, "manimgl", manimgl.PIN),
    (brag.Brag, "brag", brag.PIN),
    (huashu_motion.HuashuMotion, "huashu_motion", huashu_motion.PIN),
    (lemo_opuscar.LemoOpuscar, "lemo_opuscar", lemo_opuscar.PIN),
    (vox_director.VoxDirector, "vox_director", vox_director.PIN),
])
def test_dry_run_only_records_the_pin(tmp_path: Path, cls, key: str, pin: str) -> None:
    assert cls().run(_job(tmp_path), None, _dry_ctx()) == {key: pin}


def test_anidoodle_names_must_be_identifiers_and_sound_pack_is_never_used() -> None:
    with pytest.raises(ValueError):
        anidoodle.render_command("bad name; rm", Path("out.mp4"))
    with pytest.raises(ValueError):
        anidoodle.scaffold_command(Path("p"), "ok", fmt="5x7")
    cmd = anidoodle.render_command("hero", Path("out.mp4"))
    assert "render.mjs" in " ".join(cmd) and "--out" in cmd
    assert all("soundfetch" not in part for part in cmd)
    assert anidoodle.env()["DO_NOT_TRACK"] == "1"


def test_anidoodle_reports_what_is_missing(tmp_path: Path) -> None:
    assert any("npm install" in problem for problem in anidoodle.ready(tmp_path))


def test_manim_scene_source_cannot_inject_code() -> None:
    hostile = 'x"); import os; os.system("calc"); ("'
    source = manimgl.scene_source(hostile, [hostile, "line two"])
    tree = ast.parse(source)
    calls = {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert "system" not in calls and "__import__" not in calls
    assert not any(isinstance(n, ast.Import) for n in ast.walk(tree))
    with pytest.raises(ValueError):
        manimgl.scene_source("t", ["a"], scene="Bad Name")


def test_manim_render_command_is_vertical_and_local(tmp_path: Path) -> None:
    cmd = manimgl.render_command(tmp_path / "s.py", "StudioInsert", tmp_path, "clip", python=Path("py"))
    assert cmd[1:3] == ["-m", "manimlib"]
    assert cmd[cmd.index("-r") + 1] == "1080x1920"
    assert "-w" in cmd


def test_brag_music_is_staged_with_its_credit(tmp_path: Path) -> None:
    tracks = brag.music_tracks()
    if not tracks:
        pytest.skip("vendor/brag not cloned")
    staged = brag.stage_music(tracks[0], tmp_path)
    assert license_problem(staged) is None
    meta = json.loads(staged.with_suffix(".license.json").read_text(encoding="utf-8"))
    assert meta["license"] == "CC BY 4.0" and meta["credit"] == brag.MUSIC_CREDIT
    cues = brag.music_cues(tracks[0])
    assert cues == {} or cues["beats"]
    with pytest.raises(FileNotFoundError):
        brag.stage_music(tmp_path / "other.mp3", tmp_path)


def test_brag_brief_keeps_voice_off_and_carries_the_credit(tmp_path: Path) -> None:
    text = brag.write_brief(tmp_path, "Channel trailer").read_text(encoding="utf-8")
    assert "Voiceover: off" in text and brag.MUSIC_CREDIT in text
    assert "Voiceover: on" in brag.write_brief(tmp_path, "t", voice=True).read_text(encoding="utf-8")
    with pytest.raises(ValueError):
        brag.write_brief(tmp_path, "t", fmt="imax")


def test_huashu_spec_is_a_copy_and_render_ignores_this_repos_project(tmp_path: Path) -> None:
    grammars = huashu_motion.examples()
    if not grammars:
        pytest.skip("vendor/huashu-art-motion not cloned")
    grammar = sorted(grammars)[0]
    before = grammars[grammar].read_text(encoding="utf-8")
    spec = huashu_motion.spec_from_example(grammar, duration_s=3)
    spec["width"] = 1
    assert (spec["height"], spec["duration"]) == (1920, 3.0)
    assert grammars[grammar].read_text(encoding="utf-8") == before
    assert huashu_motion.spec_from_example(grammar)["width"] == 1080
    with pytest.raises(KeyError):
        huashu_motion.spec_from_example("not_a_grammar")
    cmd = huashu_motion.render_command(tmp_path / "s.json", tmp_path / "o.mp4")
    assert "--no-project" in cmd and cmd[cmd.index("--fps") + 1] == "30"


def test_lemo_refuses_styles_the_license_excludes(tmp_path: Path) -> None:
    if not lemo_opuscar.styles():
        pytest.skip("vendor/lemo-opuscar not cloned")
    for slug in lemo_opuscar.RESTRICTED:
        with pytest.raises(lemo_opuscar.StyleRestricted):
            lemo_opuscar.style_doc(slug)
        with pytest.raises(lemo_opuscar.StyleRestricted):
            lemo_opuscar.write_brief(tmp_path, slug, "t")
    with pytest.raises(ValueError):
        lemo_opuscar.style_doc("../LICENSE")
    assert all(not s["slug"].startswith("_") for s in lemo_opuscar.styles())
    assert lemo_opuscar.find_style("Art Deco")["slug"] == "art-deco"
    text = lemo_opuscar.write_brief(tmp_path, "art-deco", "Hotel story").read_text(encoding="utf-8")
    assert "Clawd" in text and "Do not copy the style docs" in text


def test_vox_cloud_stays_off_without_key_and_explicit_yes(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.delenv("ATLASCLOUD_API_KEY", raising=False)
    assert vox_director.cloud_allowed({"vox_atlas_ok": True}) is False
    monkeypatch.setenv("ATLASCLOUD_API_KEY", "sk-test")
    assert vox_director.cloud_allowed({}) is False
    assert vox_director.cloud_allowed({"vox_atlas_ok": "yes"}) is False
    assert vox_director.cloud_allowed({"vox_atlas_ok": True}) is True
    if (vox_director.SKILL / "references" / "beat-layer.md").is_file():
        assert "hook_payoff" in vox_director.arcs()
        brief = vox_director.write_brief(tmp_path, "Why money exists", "timeline").read_text(encoding="utf-8")
        assert "No Atlas Cloud" in brief
        with pytest.raises(KeyError):
            vox_director.write_brief(tmp_path, "t", "not_an_arc")
    with pytest.raises(KeyError):
        vox_director.reference("../../etc/passwd")
