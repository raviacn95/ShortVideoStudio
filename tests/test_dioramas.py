"""Animated diorama templates: CLI validation (fast) and real frames per scene (needs Chromium)."""
from __future__ import annotations

import importlib.util
import io
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("render_diorama", ROOT / "scripts" / "render_diorama.py")
rd = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rd)


def test_twenty_four_heritage_sites_and_four_classics():
    assert len(set(rd.HERITAGE)) == 24
    assert rd.CLASSIC == ("blockparty", "matchday", "grandprix", "harbour")
    assert rd.TEMPLATES == rd.HERITAGE + rd.CLASSIC


def test_all_means_the_heritage_set_only():
    assert rd.parse_args(["all"]).templates == rd.HERITAGE
    assert rd.parse_args(["classic"]).templates == rd.CLASSIC
    assert rd.parse_args(["taj"]).templates == ("taj",)


def test_headline_language():
    assert rd.parse_args(["taj"]).lang == "en"
    assert rd.parse_args(["taj", "--lang", "hi"]).lang == "hi"
    with pytest.raises(SystemExit):
        rd.parse_args(["taj", "--lang", "fr"])


def test_unknown_template_is_rejected():
    with pytest.raises(SystemExit):
        rd.parse_args(["volcano"])


@pytest.mark.parametrize("flags", [["--seconds", "0"], ["--fps", "500"], ["--size", "1081x1920"], ["--size", "big"]])
def test_bad_numbers_are_rejected(flags):
    with pytest.raises(SystemExit):
        rd.parse_args(["taj", *flags])


def test_rendering_stays_on_the_cpu():
    assert "--use-angle=swiftshader" in rd.CHROMIUM_ARGS
    assert not any("d3d11" in flag for flag in rd.CHROMIUM_ARGS)


@pytest.fixture(scope="module")
def browser():
    pytest.importorskip("playwright.sync_api")
    if not rd.BUNDLE.is_file():
        pytest.skip("bundle not built: npm --prefix fx3d run build:dioramas")
    with rd.browser_session() as session:
        yield session


def _frames(browser, name, **options):
    size = {"width": 270, "height": 480, "fps": 30, "seconds": 8}
    with rd.open_scene(name, browser=browser, **size, **options) as scene:
        return scene.info, scene.frame(0), scene.frame(1), scene.frame(90), scene.frame(239)


def _difference(a: bytes, b: bytes) -> float:
    """Mean per-channel pixel difference between two JPEG frames."""
    from PIL import Image, ImageChops, ImageStat

    pair = (Image.open(io.BytesIO(data)).convert("RGB") for data in (a, b))
    return sum(ImageStat.Stat(ImageChops.difference(*pair)).mean) / 3


@pytest.mark.parametrize("name", rd.HERITAGE)
def test_heritage_scene_is_alive_and_loops(browser, name):
    info, first, second, later, last = _frames(browser, name)
    assert info["movers"] >= 15
    assert first[:2] == b"\xff\xd8"
    assert first != later
    # The jump from the last frame back to the first must look like any other single step.
    assert _difference(last, first) <= 1.6 * _difference(first, second) + 0.3


@pytest.mark.parametrize("name,expected", [
    ("blockparty", {"ferrisCabins": 10, "hoopPlayers": 3, "divers": 1}),
    ("matchday", {"fans": 1720, "goals": 1}),
    ("grandprix", {"cars": 10, "pitStops": 3}),
    ("harbour", {"ferries": 1, "passengers": 8, "seabedHidden": True}),
])
def test_classic_scene_renders(browser, name, expected):
    info, first, _, later, _ = _frames(browser, name)
    assert info == expected
    assert first != later


def test_hindi_headline_changes_the_picture(browser):
    assert _frames(browser, "taj")[1] != _frames(browser, "taj", lang="hi")[1]
