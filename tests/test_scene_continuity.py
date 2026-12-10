import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import scene_continuity as sc  # noqa: E402


def picture(tmp_path: Path, name: str, blue: int) -> Path:
    path = tmp_path / name
    cv2.imwrite(str(path), np.full((400, 400, 3), (blue, 120, 120), np.uint8))
    return path


def fake_faces(monkeypatch, per_image: dict[int, list[tuple[int, int, int]]]):
    """Faces are looked up by the picture's blue value, so flat synthetic pictures can stand in for scenes."""
    monkeypatch.setattr(sc, "main_faces", lambda im: per_image[int(im[0, 0, 0])])


def test_palette_distance_is_zero_for_the_same_picture_and_large_for_unlike_ones():
    red = np.full((50, 50, 3), (0, 0, 255), np.uint8)
    green = np.full((50, 50, 3), (0, 255, 0), np.uint8)
    assert sc.palette_distance(red, red) < 0.01
    assert sc.palette_distance(red, green) > 0.8


def test_missing_duplicate_and_ok_scenes_are_told_apart(tmp_path, monkeypatch):
    anchor, ok, missing, double = (picture(tmp_path, f"{n}.png", b) for n, b in
                                   (("anchor", 10), ("ok", 10), ("missing", 11), ("double", 12)))
    face = (100, 60, 60)
    fake_faces(monkeypatch, {10: [face], 11: [], 12: [face, (250, 60, 60)]})
    findings, scores = sc.check(anchor, [ok, missing, double], cast=1)
    by_scene = {f.scene: f for f in findings}
    assert "ok.png" not in by_scene
    assert by_scene["missing.png"].severity == "ERROR" and "missing" in by_scene["missing.png"].message
    assert by_scene["double.png"].severity == "ERROR" and "duplicate" in by_scene["double.png"].message
    assert scores["ok.png"] > 0.9


def test_a_second_cast_member_is_allowed_when_cast_is_two(tmp_path, monkeypatch):
    anchor, two = picture(tmp_path, "a.png", 10), picture(tmp_path, "t.png", 12)
    fake_faces(monkeypatch, {10: [(100, 60, 60)], 12: [(100, 60, 60), (250, 60, 60)]})
    findings, _ = sc.check(anchor, [two], cast=2)
    assert findings == []
