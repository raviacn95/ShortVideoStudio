"""Graph, map-route and stick-figure reel templates (adapters/reel_templates.py). No renderer is started."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from adapters import reel_templates as rt

GRAPH = {"label": "Followers", "values": [1, 5, 20]}
CAPTION_JS = "const capText = s => s.replace(/[^\\p{L}\\p{N}% ]/gu, '');\n"


@pytest.fixture
def engine(monkeypatch, tmp_path):
    """A stand-in for the vendored stick-figure engine."""
    template = tmp_path / "skills" / "stick-figure" / "engine" / "template"
    (template / "web").mkdir(parents=True)
    (template / "audio").mkdir()
    (template / "web" / "main.js").write_text(CAPTION_JS, encoding="utf-8")
    (template / "web" / "shots.js").write_text("SHOTS.push({});\n", encoding="utf-8")
    (template / "web" / "words.js").write_text("const WORDS=[];", encoding="utf-8")
    (template / "script.json").write_text('["example"]', encoding="utf-8")
    (template / "audio.py").write_text("# example mix", encoding="utf-8")
    (template / "audio" / "vo_kokoro.wav").write_bytes(b"example-voice")
    monkeypatch.setattr(rt, "SKILLS", tmp_path / "skills")
    return template


@pytest.mark.parametrize("key", ["out", "template"])
def test_spec_cannot_choose_where_files_go(key):
    with pytest.raises(ValueError, match=key):
        rt.check_spec("graph", {**GRAPH, key: "../../elsewhere"})


@pytest.mark.parametrize("template, spec, missing", [
    ("graph", {"values": [1, 2]}, "label"),
    ("map-route", {"destination": "Taj Mahal", "minutes": 18}, "distance"),
])
def test_spec_needs_the_users_own_facts(template, spec, missing):
    with pytest.raises(ValueError, match=missing):
        rt.check_spec(template, spec)


def test_only_the_approved_chart_templates_run():
    with pytest.raises(ValueError, match="minecraft"):
        rt.check_spec("minecraft", {})


def test_chart_renders_beside_the_output_and_moves_the_video_there(monkeypatch, tmp_path):
    seen = {}

    def fake_run(command, **kwargs):
        seen["command"], seen["env"] = command, kwargs["env"]
        spec_path = Path(command[-1])
        seen["spec"] = json.loads(spec_path.read_text(encoding="utf-8"))
        spec_path.with_suffix(".mp4").write_bytes(b"v" * 2000)
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(rt, "ready", lambda: [])
    monkeypatch.setattr(rt.subprocess, "run", fake_run)

    made = rt.render_chart("graph", GRAPH, tmp_path / "clips" / "graph.mp4")

    assert made.read_bytes() == b"v" * 2000
    assert seen["spec"] == GRAPH
    assert seen["command"][1] == "-I" and Path(seen["command"][2]).parts[-2:] == ("graph", "build.py")
    assert seen["env"]["DO_NOT_TRACK"] == "1"


def test_chart_failure_reports_why(monkeypatch, tmp_path):
    monkeypatch.setattr(rt, "ready", lambda: [])
    monkeypatch.setattr(rt.subprocess, "run",
                        lambda command, **kwargs: subprocess.CompletedProcess(command, 1, "", "spec: bad values"))

    with pytest.raises(RuntimeError, match="bad values"):
        rt.render_chart("graph", GRAPH, tmp_path / "graph.mp4")


def test_new_reel_starts_without_the_example_voice_and_keeps_hindi_vowel_marks(engine, tmp_path):
    reel = rt.new_reel(tmp_path / "mine")

    assert not (reel / "web" / "words.js").exists() and not (reel / "audio.py").exists()
    assert "\\p{M}" in (reel / "web" / "main.js").read_text(encoding="utf-8")
    assert "\\p{M}" not in (engine / "web" / "main.js").read_text(encoding="utf-8")


def test_example_reel_is_ready_to_render(engine, tmp_path):
    reel = rt.new_reel(tmp_path / "pirate", example=True)

    assert (reel / "audio" / "vo.wav").read_bytes() == b"example-voice"
    assert (reel / "web" / "words.js").is_file() and (reel / "audio.py").is_file()


def test_new_reel_never_overwrites_a_folder(engine, tmp_path):
    (tmp_path / "mine").mkdir()

    with pytest.raises(FileExistsError):
        rt.new_reel(tmp_path / "mine")


def _studio_voice(tmp_path: Path, words: list[str]) -> tuple[Path, Path]:
    wav, timed = tmp_path / "voice.wav", tmp_path / "voice_words.json"
    wav.write_bytes(b"studio-voice")
    timed.write_text(json.dumps({"words": [{"word": w, "start": i * 0.5, "end": i * 0.5 + 0.4}
                                           for i, w in enumerate(words)]}), encoding="utf-8")
    return wav, timed


def test_studio_voice_becomes_captions_by_sentence(engine, tmp_path):
    reel = rt.new_reel(tmp_path / "mine")
    (reel / "script.json").write_text(json.dumps(["छठ में डूबते", "सूरज को"], ensure_ascii=False), encoding="utf-8")

    rt.set_voice(reel, *_studio_voice(tmp_path, ["छठ", "में", "डूबते", "सूरज", "को"]))

    text = (reel / "web" / "words.js").read_text(encoding="utf-8")
    words = json.loads(text.removeprefix("const WORDS=").removesuffix(";"))
    assert [w["line"] for w in words] == [0, 0, 0, 1, 1]
    assert words[2] == {"w": "डूबते", "s": 1.0, "e": 1.4, "line": 0}
    assert (reel / "audio" / "vo.wav").read_bytes() == b"studio-voice"
    assert (reel / "web" / "warp.js").read_text(encoding="utf-8") == "window.WARP=null;\n"


def test_voice_that_does_not_match_the_script_is_refused(engine, tmp_path):
    reel = rt.new_reel(tmp_path / "mine")

    with pytest.raises(ValueError, match="2 words"):
        rt.set_voice(reel, *_studio_voice(tmp_path, ["one", "two"]))


def test_reel_without_a_voice_is_not_rendered(engine, monkeypatch, tmp_path):
    monkeypatch.setattr(rt, "ready", lambda: [])

    with pytest.raises(FileNotFoundError, match="vo.wav"):
        rt.render_reel(rt.new_reel(tmp_path / "mine"), tmp_path / "out.mp4")


def test_shots_are_shared_between_workers():
    assert rt.shot_groups(5, 4) == ["0,4", "1", "2", "3"]
    assert rt.shot_groups(2, 4) == ["0", "1"]


def test_dry_run_only_records_the_pin(tmp_path):
    job = SimpleNamespace(params={"reel_template": "graph", "reel_spec": GRAPH}, dir=tmp_path)

    assert rt.ReelTemplates().run(job, None, SimpleNamespace(dry_run=True)) == {"reel_templates": rt.PIN}


def test_script_is_voiced_sentence_by_sentence_and_timed(engine, tmp_path):
    import numpy as np
    import soundfile as sf

    reel = rt.new_reel(tmp_path / "mine")
    (reel / "script.json").write_text('["What if", "it rained fish"]', encoding="utf-8")

    def speak(text: str, dest: Path) -> None:
        sf.write(str(dest), np.zeros(8000 * len(text.split())), 8000)  # one second a word

    assert rt.speak_script(reel, speak) == 5

    text = (reel / "web" / "words.js").read_text(encoding="utf-8")
    words = json.loads(text.removeprefix("const WORDS=").removesuffix(";"))
    assert [w["line"] for w in words] == [0, 0, 1, 1, 1]
    assert words[0]["s"] == 0.0 and words[1]["e"] == pytest.approx(2.0, abs=0.01)
    assert words[2]["s"] == pytest.approx(2.0 + rt.SENTENCE_GAP_S, abs=0.01)  # after the pause
    assert sf.info(str(reel / "audio" / "vo.wav")).duration == pytest.approx(5.0 + rt.SENTENCE_GAP_S, abs=0.01)


def test_engine_renderer_runs_as_commonjs_inside_a_module_repo(engine, monkeypatch, tmp_path):
    """This repo's package.json says "type": "module", so node would refuse the engine's render.js."""
    tools = engine.parent / "tools"
    tools.mkdir()
    (tools / "render.js").write_text("require('playwright');", encoding="utf-8")
    reel = rt.new_reel(tmp_path / "mine")
    seen = []

    def popen(command, **kwargs):
        seen.append(Path(command[1]).read_text(encoding="utf-8") if command[1].endswith(".cjs") else command[1])
        (reel / "seg" / "shot_00.mp4").write_bytes(b"shot")
        return SimpleNamespace(wait=lambda timeout=None: 0, poll=lambda: 0, kill=lambda: None)

    monkeypatch.setattr(rt.subprocess, "Popen", popen)
    monkeypatch.setattr(rt, "_run", lambda command, **kwargs: None)

    rt._render_shots(reel, 4, 60)

    assert seen == ["require('playwright');"]
