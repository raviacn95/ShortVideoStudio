from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from adapters import hypit
from studio.clip.reference import pacing_profile, shot_profile, writer_targets
from studio.pipeline import FatalStageError


def _three_shots(dest: Path) -> Path:
    colors = ["red", "blue", "green"]
    inputs = []
    for c in colors:
        inputs += ["-f", "lavfi", "-i", f"color=c={c}:s=180x320:d=1.5:r=30"]
    graph = "".join(f"[{i}:v]" for i in range(3)) + "concat=n=3:v=1:a=0[v]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", graph, "-map", "[v]", str(dest)], check=True)
    return dest


def test_cuts_and_shot_lengths_from_a_real_video(tmp_path: Path) -> None:
    profile = pacing_profile(_three_shots(tmp_path / "ref.mp4"), speech=False)
    assert profile["shots"] == 3
    assert [round(c) for c in profile["cuts"]] == [2, 3] or [round(c, 1) for c in profile["cuts"]] == [1.5, 3.0]
    assert abs(profile["shot_s"]["median"] - 1.5) < 0.1
    assert profile["targets"]["hook_max_s"] <= 1.6


def test_writer_targets_follow_the_rhythm() -> None:
    profile = shot_profile([2.0, 4.0, 6.0, 8.0, 10.0, 12.0], 14.0)
    profile["speech"] = {"wps": 3.0}
    assert writer_targets(profile) == {"lines": 7, "words_per_line": 6, "hook_max_s": 2.0}


def test_hypit_missing_is_a_clear_error(tmp_path: Path) -> None:
    with pytest.raises(FatalStageError, match="npm install --prefix vendor/hypit"):
        hypit.launcher(tmp_path)
    assert hypit.available(tmp_path) is False
