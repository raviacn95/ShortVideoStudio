"""cinematic-film engine adapter: wiring, Hindi shaping/timing fixes, and the heritage film builder."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import types
from pathlib import Path

import pytest

from adapters import cinematic_film as cf
from adapters import heritage_film as hf
from adapters.cinematic_shim import shaping
from studio.config import load_config, validate

ROOT = Path(__file__).resolve().parents[1]


def test_provider_is_registered_with_the_pin():
    cfg = load_config()
    entry = cfg.pipeline["providers"]["cinematic_film"]
    assert entry["commit"] == cf.PIN and entry["license"] == "MIT"
    errors, warnings = validate(cfg)
    assert not [p for p in errors + warnings if "cinematic_film" in p]


def test_dry_run_records_only_the_pin():
    class Job:
        params = {"heritage_sites": ["taj"]}

    class Ctx:
        dry_run = True

    assert cf.CinematicFilm().run(Job(), None, Ctx()) == {"cinematic_film": cf.PIN}


def test_engine_runs_with_utf8_and_the_shim():
    env = cf.engine_env()
    assert env["PYTHONUTF8"] == "1"
    assert Path(env["PYTHONPATH"].split(";" if sys.platform == "win32" else ":")[0]) == cf.SHIM


def test_only_known_engine_scripts_can_run(tmp_path):
    cmd = cf.script_command("render.py", tmp_path, "--cues", python=Path("py"))
    assert cmd[1].endswith("render.py") and cmd[2:] == ["--project", str(tmp_path), "--cues"]
    for name in ("tts_say.py", "../evil.py", "nope.py"):
        with pytest.raises(ValueError):
            cf.script_command(name, tmp_path, python=Path("py"))


def test_speech_weight_matches_upstream_for_english_and_counts_hindi():
    assert shaping.speech_weight("Hello, world!") == 10
    assert shaping.speech_weight("ताज महल") == 6  # त ा ज म ह ल
    assert shaping.speech_weight("1653.") == 0


def test_only_complex_scripts_take_the_shaping_path():
    assert shaping.needs_shaping("ताज महल")
    assert not shaping.needs_shaping("Agra · 1653 — ₹200 at 45° “quoted”")


def test_clusters_never_split_a_matra_or_a_conjunct():
    assert shaping.clusters("किला") == ["कि", "ला"]
    assert shaping.clusters("क्षमा") == ["क्ष", "मा"]
    assert shaping.clusters("ab") == ["a", "b"]


def test_word_time_in_hindi_is_not_the_line_start():
    assert shaping.word_fraction("आगरा का ताज महल", "ताज") > 0.3
    assert shaping.word_fraction("from cherry to cup", "cup") == pytest.approx(12 / 15)
    with pytest.raises(ValueError):
        shaping.word_fraction("ताज महल", "क़िला")


def test_every_diorama_has_narration_in_both_languages():
    rd = hf.diorama_module()
    sites = hf.load_sites()
    assert set(sites["sites"]) == set(rd.HERITAGE)
    for entry in sites["sites"].values():
        assert all(entry[key].strip() for key in ("name_en", "name_hi", "en", "hi"))


@pytest.mark.parametrize("lang", ["en", "hi"])
def test_story_has_intro_one_line_per_site_and_outro(lang):
    script = hf.story(["taj", "mysore"], lang)
    lines = [line for take in script["takes"] for line in take["lines"]]
    assert [line["id"] for line in lines] == [1, 2, 3, 4]
    assert [line.get("site") for line in lines] == [None, "taj", "mysore", None]
    assert all(line["text"] == line["spoken"] for line in lines)


@pytest.mark.parametrize("sites,lang", [(["atlantis"], "en"), ([], "en"), (["taj"], "fr"), (["taj", "taj"], "en")])
def test_bad_story_requests_are_rejected(sites, lang):
    with pytest.raises(ValueError):
        hf.story(sites, lang)


def test_narration_is_written_per_line_in_utf8(tmp_path):
    spoken = []

    def speak(text: str, dest: Path) -> None:
        spoken.append(text)
        dest.write_bytes(b"RIFF")

    hf.write_narration(tmp_path, hf.story(["taj"], "hi"), speak)
    data = json.loads((tmp_path / "audio" / "segments.json").read_text(encoding="utf-8"))["segments"]
    assert [s["id"] for s in data] == [1, 2, 3]
    assert "ताज महल" in data[1]["caption"] and data[1]["vo"] == spoken[1]
    assert (tmp_path / "audio" / "lines" / "seg03.wav").is_file()


@pytest.mark.skipif(not cf.available(), reason="engine environment not installed")
def test_shim_patches_the_engine_inside_its_own_interpreter():
    code = ("import sys; sys.path.insert(0, sys.argv[1]); import engine, captions;"
            "r = engine.Res(1.0);"
            "print(engine.text_width.__module__, engine.Doc.W.__module__, captions.words_with_times.__module__);"
            "print(engine.text_width(r, 'कि', 100) < engine.text_width(r, 'क', 100) + engine.text_width(r, 'ि', 100) + 1)")
    out = subprocess.run([str(cf.python_exe()), "-c", code, str(cf.SCRIPTS)], capture_output=True, text=True,
                         encoding="utf-8", env=cf.engine_env(), check=True).stdout.split()
    assert out == ["shaping", "shaping", "shaping", "True"]


def _heritage_shots(tmp_path, monkeypatch, duration, spoken):
    """Run the heritage scene against a stand-in engine and return its camera shots."""
    shots = []

    class _Film:
        def __init__(self, seconds, **_kwargs):
            self.duration = seconds

        def add(self, _item):
            pass

        def shot(self, t, x, y, zoom, **_kwargs):
            shots.append((t, zoom))

    class _Item:
        def __init__(self, *_args, **_kwargs):
            pass

    names = {"Film": _Film, "Print": _Item, "BigText": _Item, "PenMark": _Item, "StringLine": _Item,
             "text_width": lambda *_args: 1.0}
    monkeypatch.setitem(sys.modules, "engine", types.SimpleNamespace(**names))
    monkeypatch.setitem(sys.modules, "skia", types.SimpleNamespace())
    source = Path(__file__).resolve().parents[1] / "adapters" / "cinematic_shim" / "heritage_scene.py"
    (tmp_path / "scene.py").write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    lines = [{"id": key, **({"site": key, "label": key} if key.startswith("s") else {})} for key in spoken]
    (tmp_path / "script.json").write_text(json.dumps({"title": "T", "live_fps": 15, "takes": [{"lines": lines}]}),
                                          encoding="utf-8")
    spec = importlib.util.spec_from_file_location("heritage_scene_under_test", tmp_path / "scene.py")
    scene = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scene)
    doc = types.SimpleNamespace(duration=duration, res=lambda: None,
                                L=lambda key: spoken[key][0], E=lambda key: spoken[key][1])
    scene.build_film(doc)
    return shots


@pytest.mark.parametrize("duration", [24.3, 21.9])
def test_heritage_pull_back_waits_for_the_closing_line(tmp_path, monkeypatch, duration):
    spoken = {"open": (0.9, 3.8), "s1": (4.0, 9.4), "s2": (9.6, 14.2), "s3": (14.4, 19.0), "close": (19.2, 21.6)}

    shots = _heritage_shots(tmp_path, monkeypatch, duration, spoken)

    wide = [t for t, zoom in shots if zoom < 0.5]
    assert min(wide) >= spoken["close"][1], "the overview would sit under the closing caption"
    assert min(wide) < duration
    assert [t for t, _ in shots] == sorted(t for t, _ in shots)
