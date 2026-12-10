from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from adapters import mythology_styles as myth
from studio.assemble.ass import build_ass
from studio.assemble.render import _caption_brand, _series_music
from studio.config import load_config, validate
from studio.visuals.motion import contrast_ratio

EXPECTED_BPM = {"folk_scroll": (72, 88), "cutout_puppets": (80, 100), "luminous_diorama": (65, 85),
                "painterly_storybook": (60, 80), "cinematic_cel": (90, 115), "chibi_cartoon": (85, 105),
                "pixel_art": (85, 110)}
EXPECTED_PALETTE = {"folk_scroll": "#25112F", "cutout_puppets": "#B96924", "luminous_diorama": "#101B38",
                    "painterly_storybook": "#EEE2C9", "cinematic_cel": "#F5AE73", "chibi_cartoon": "#D8B283",
                    "pixel_art": "#182544"}
STYLE_IDS = sorted(EXPECTED_BPM)


def _ctx(options: dict | None = None) -> SimpleNamespace:
    return SimpleNamespace(cfg=load_config(), stage_cfg=SimpleNamespace(options=options or {}))


def test_all_seven_skills_are_installed_with_matching_names() -> None:
    assert sorted(myth.STYLES) == STYLE_IDS
    for style in STYLE_IDS:
        path = myth.skill_path(style)
        text = path.read_text(encoding="utf-8")
        assert f"name: {myth.STYLES[style]['skill']}\n" in text
        assert path.parent.name == myth.STYLES[style]["skill"]
        assert myth.description(style).startswith("Turn an Indian or Hindu mythology voiceover")


@pytest.mark.parametrize("style", STYLE_IDS)
def test_skill_sections_palette_and_bpm_are_parsed_from_the_file(style: str) -> None:
    parts = myth.sections(style)
    assert [name for name in myth.SECTIONS if name not in parts] == []
    assert all(len(parts[name]) > (5 if name == "Reference match" else 20) for name in myth.SECTIONS)
    assert myth.palette(style)[0] == EXPECTED_PALETTE[style]
    assert len(myth.palette(style)) >= 5
    assert myth.bpm_range(style) == EXPECTED_BPM[style]


@pytest.mark.parametrize("style", STYLE_IDS)
def test_caption_look_is_readable_and_inside_the_skills_safe_rectangle(style: str) -> None:
    over = myth.caption_overrides(style)
    caps, box = over["captions"], over["caption_box"]
    assert contrast_ratio(caps["color"], caps["stroke"]) >= 4.5
    assert 54 <= caps["size"] <= 68 and caps["max_lines"] <= 2 and caps["uppercase"] is False
    assert caps["words_min"] <= caps["words_max"] <= 6
    assert (box["x0"], box["x1"]) == (90, 900) and 240 <= box["y0"] < box["y1"] <= 1500
    assert box["y0"] <= caps["position"] * 1920 <= box["y1"]


def test_series_providers_and_still_prompts_are_configured() -> None:
    cfg = load_config()
    errors, warnings = validate(cfg)
    assert errors == [] and [w for w in warnings if "myth" in w] == []
    assert cfg.pipeline["providers"]["mythology_styles"]["class"] == "adapters.mythology_styles:MythologyStyles"
    styles = cfg.pipeline["stages"]["visuals"]["options"]["ai_styles"]
    for style in STYLE_IDS:
        series = cfg.series_cfg(myth.SERIES[style])
        assert series["style_skill"] == myth.STYLES[style]["skill"] and series["language"] == "hi-IN"
        over = myth.caption_overrides(style)
        assert series["captions"] == over["captions"] and series["caption_box"] == over["caption_box"]
        assert styles[myth.SERIES[style]] == myth.STYLES[style]["flux"]
        assert "{prompt}" in styles[myth.SERIES[style]] and "No text" in styles[myth.SERIES[style]]
        assert myth.style_for_series(myth.SERIES[style]) == style
    assert myth.style_for_series("explainer") is None


def test_caption_brand_layers_series_then_stage_options() -> None:
    plain = _caption_brand(_ctx(), "explainer")
    assert plain["captions"]["highlight"] == "#FFD400" and plain["caption_box"]["y0"] == 260
    folk = _caption_brand(_ctx(), "myth_folk_scroll")
    assert folk["captions"]["highlight"] == "#D8A52B" and folk["caption_box"]["y1"] == 580
    forced = _caption_brand(_ctx({"captions": {"highlight": "#123456"}}), "myth_folk_scroll")
    assert forced["captions"]["highlight"] == "#123456" and forced["captions"]["color"] == "#F3E3B9"
    assert _caption_brand(_ctx(), None)["captions"] == plain["captions"]


def test_series_caption_look_reaches_the_ass_file() -> None:
    words = [{"word": w, "start": i * 0.4, "end": i * 0.4 + 0.35} for i, w in enumerate("the exile begins at dawn".split())]
    brand = _caption_brand(_ctx(), "myth_folk_scroll")
    ass = build_ass(words, 1080, 1920, brand, "Arial")
    centre = int(1920 * myth.caption_overrides("folk_scroll")["captions"]["position"])
    assert f"\\pos(495,{centre})" in ass
    assert "&H" in ass and "#" not in ass.split("[Events]")[0]
    assert "Caption,Arial,62" in ass


def test_brief_restates_the_skill_without_drift(tmp_path: Path) -> None:
    for style in STYLE_IDS:
        path = myth.write_brief(tmp_path / style, "Ahalya's curse", style)
        text = path.read_text(encoding="utf-8")
        assert myth.SERIES[style] in text and str(myth.skill_path(style)) in text
        assert "voiceover is the editorial master" in text and "never inside generated art" in text
        for hex_value in myth.palette(style):
            assert hex_value in text
        assert myth.sections(style)["Style rejection checks"] in text
        assert ("Pixel grid" in text) == (style == "pixel_art")
    with pytest.raises(KeyError):
        myth.write_brief(tmp_path, "x", "anime")


def test_pixel_grid_helpers() -> None:
    assert myth.pixel_filter() == "scale=iw*3:ih*3:flags=neighbor"
    assert myth.PIXEL_NATIVE[0] * myth.PIXEL_SCALE == 1080 and myth.PIXEL_NATIVE[1] * myth.PIXEL_SCALE == 1920
    assert [fps for fps in (6, 8, 10, 12, 15) if myth.pixel_fps_ok(fps)] == [6, 10, 15]


def test_provider_dry_run_pins_the_skill_pack_and_real_run_writes_the_brief(tmp_path: Path) -> None:
    provider = myth.MythologyStyles()
    dry = SimpleNamespace(dry_run=True)
    job = SimpleNamespace(params={}, dir=tmp_path, topic="Sati's choice", series="explainer")
    assert provider.run(job, None, dry) == {"mythology_styles": myth.fingerprint()}
    assert re.fullmatch(r"[0-9a-f]{16}", myth.fingerprint())
    live = SimpleNamespace(dry_run=False)
    assert provider.run(job, None, live) == {"mythology_styles": myth.fingerprint()}
    assert not (tmp_path / myth.BRIEF).exists()
    job.series = "myth_pixel_art"
    assert provider.run(job, None, live) == {"mythology_styles": myth.BRIEF}
    assert "Pixel grid" in (tmp_path / myth.BRIEF).read_text(encoding="utf-8")
    job.params = {"myth_style": "chibi_cartoon"}
    provider.run(job, None, live)
    assert "Chibi Myths brief" in (tmp_path / myth.BRIEF).read_text(encoding="utf-8")


def test_calm_myth_series_get_a_generated_bansuri_bed_and_cel_a_licensed_track(tmp_path: Path) -> None:
    options = {"music_series": load_config().pipeline["stages"]["assemble"]["options"]["music_series"]}
    for series in ("myth_folk_scroll", "myth_luminous_diorama"):
        path, record = _series_music(_ctx(options), {"series": series}, 6.0, tmp_path / "music.wav")
        assert path.is_file() and record["license"] == "original" and "bansuri" in record["style"]
    path, record = _series_music(_ctx(options), {"series": "myth_cinematic_cel"})
    assert path.name == "Impact Moderato.mp3" and record["commercial_use"] is True and "CC BY 4.0" in record["attribution"]
    assert _series_music(_ctx(options), {"series": "explainer"}) is None
    assert _series_music(_ctx(), {"series": "myth_folk_scroll"}) is None


def test_bansuri_bed_is_deterministic_stereo_and_quiet_at_the_edges() -> None:
    from studio.assemble import bansuri

    first, second = bansuri.render(8.0), bansuri.render(8.0)
    assert first.shape == (8 * bansuri.SR, 2) and (first == second).all()
    assert abs(first).max() <= 0.71 and abs(first[:200]).max() < 0.01 and abs(first[-200:]).max() < 0.01
    assert bansuri.render(1.0).shape[0] == int((bansuri.ENTRY_S + bansuri.TAIL_S) * bansuri.SR)
    assert all(bansuri.LADDER[i] < bansuri.LADDER[i + 1] for i in range(len(bansuri.LADDER) - 1))
