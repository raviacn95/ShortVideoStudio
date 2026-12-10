from __future__ import annotations

import cv2
import numpy as np

import adapters.freestock as freestock
import studio.ffmpeg as ff
from studio.story.retention import gate_c
from studio.visuals.prefetch import wanted_prompts

X264 = ["-f", "rawvideo", "-pix_fmt", "bgr24", "-i", "pipe:0", "-c:v", "libx264", "-preset", "ultrafast", "-tune", "film", "-crf", "20", "-pix_fmt", "yuv420p", "out.mp4"]


def test_hw_args_swaps_x264_for_qsv(monkeypatch) -> None:
    monkeypatch.setattr(ff, "qsv_ok", lambda: True)
    out = ff.hw_args(X264)
    assert out[out.index("-c:v") + 1] == "h264_qsv"
    assert out[out.index("-global_quality") + 1] == "20" and "-crf" not in out
    assert out[out.index("-preset") + 1] == "veryfast" and "-tune" not in out
    assert out[2:4] == ["-pix_fmt", "bgr24"]  # the input's pixel format is left alone
    assert out[-3:] == ["-pix_fmt", "nv12", "out.mp4"]


def test_hw_args_unchanged_without_gpu_or_x264(monkeypatch) -> None:
    monkeypatch.setattr(ff, "qsv_ok", lambda: False)
    assert ff.hw_args(X264) == X264
    monkeypatch.setattr(ff, "qsv_ok", lambda: True)
    copy = ["-i", "a.mp4", "-c", "copy", "b.mp4"]
    assert ff.hw_args(copy) == copy


def test_run_encodes_on_whatever_this_machine_has(tmp_path) -> None:
    dest = tmp_path / "x.mp4"
    ff.run(["-f", "lavfi", "-i", "color=red:s=320x568:d=0.5", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", str(dest)])
    assert dest.stat().st_size > 500


def test_punch_still_is_a_tighter_frame(tmp_path) -> None:
    src = tmp_path / "a.jpg"
    cv2.imwrite(str(src), np.full((1248, 768, 3), 128, np.uint8))
    out = freestock.punch_still(src, tmp_path / "ab.jpg")
    h, w = cv2.imread(str(out)).shape[:2]
    assert (w, h) == (int(768 * freestock.PUNCH_CROP), int(1248 * freestock.PUNCH_CROP))


def test_prefetch_orders_first_shots_and_skips_cached(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(freestock, "AI_CACHE", tmp_path)
    data = {"ai_images": {"1": ["b one", "b two"], "0": "a one"}}
    style = "Art, {prompt}."
    assert wanted_prompts(data, style, keyed=False) == ["Art, a one.", "Art, b one."]
    assert wanted_prompts(data, style, keyed=True) == ["Art, a one.", "Art, b one.", "Art, b two."]
    freestock.ai_cache_file("Art, a one.").write_bytes(b"x")
    assert wanted_prompts(data, style, keyed=False) == ["Art, b one."]


def test_writer_hits_count_as_pattern_interrupts() -> None:
    shots = [{"id": i, "type": t, "start": i * 3.5, "end": i * 3.5 + 3.5, "tension": 20 + 15 * (i % 4), "interrupt": i in (2, 4, 6)}
             for i, t in enumerate(["close", "wide", "medium", "close", "wide", "medium", "close", "wide"])]
    assert not any("pattern interrupt" in x for x in gate_c(shots))
    plain = [{**s, "interrupt": False} for s in shots]
    assert any("pattern interrupt" in x for x in gate_c(plain))
