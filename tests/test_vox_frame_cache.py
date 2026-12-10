"""Only the frames whose beat or drawing code changed are thrown away and drawn again."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runs" / "vox"))
frame_cache = pytest.importorskip("frame_cache")   # runs/ is not in git


@pytest.fixture
def film(tmp_path: Path) -> tuple[Path, Path, dict]:
    root, frames = tmp_path / "vox", tmp_path / "frames"
    (root / "web").mkdir(parents=True)
    frames.mkdir()
    for name in ("collage.js", "stickshots.js"):
        (root / "web" / name).write_text("one", encoding="utf-8")
    beats = [{"start": 0.0, "end": 1.0, "card": "", "label": "a"},
             {"start": 1.0, "end": 2.0, "card": "", "label": "b", "scene": {"kind": "stick"}}]
    return root, frames, {"total": 2.0, "beats": beats}


def drawn(frames: Path) -> set[int]:
    return {int(p.stem) for p in frames.glob("*.jpg")}


def render_all(frames: Path, count: int) -> None:
    for n in range(count):
        (frames / f"{n:05d}.jpg").write_bytes(b"x")


def first_render(film) -> None:
    root, frames, timeline = film
    frame_cache.prune(timeline, root, frames, 12)
    render_all(frames, 25)


def test_unchanged_film_keeps_every_frame(film):
    root, frames, timeline = film
    first_render(film)
    assert frame_cache.prune(timeline, root, frames, 12) == 0
    assert drawn(frames) == set(range(25))


def test_changed_beat_drops_only_its_frames(film):
    root, frames, timeline = film
    first_render(film)
    changed = {**timeline, "beats": [{**timeline["beats"][0], "label": "z"}, timeline["beats"][1]]}
    assert frame_cache.prune(changed, root, frames, 12) == 12
    assert drawn(frames) == set(range(12, 25))


def test_scene_code_change_drops_only_that_kind(film):
    root, frames, timeline = film
    first_render(film)
    (root / "web" / "stickshots.js").write_text("two", encoding="utf-8")
    frame_cache.prune(timeline, root, frames, 12)
    assert drawn(frames) == set(range(12))


def test_shared_code_change_drops_everything(film):
    root, frames, timeline = film
    first_render(film)
    (root / "web" / "collage.js").write_text("two", encoding="utf-8")
    frame_cache.prune(timeline, root, frames, 12)
    assert drawn(frames) == set()


def test_shorter_film_drops_frames_past_the_end(film):
    root, frames, timeline = film
    first_render(film)
    frame_cache.prune({**timeline, "total": 1.0, "beats": timeline["beats"][:1]}, root, frames, 12)
    assert max(drawn(frames)) <= 12
