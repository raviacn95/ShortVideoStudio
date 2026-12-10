import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import flow_slot  # noqa: E402


def test_find_flow_clips_matches_names_and_ignores_others(tmp_path):
    for name in ("flow_s1_cockpit.mp4", "flow_s3_runway.MP4", "notes.txt", "flow_cockpit.mp4", "flow_sx_bad.mp4"):
        (tmp_path / name).write_bytes(b"x")
    found = flow_slot.find_flow_clips(tmp_path)
    assert sorted(found) == [1, 3]


def test_missing_folder_gives_no_clips(tmp_path):
    assert flow_slot.find_flow_clips(tmp_path / "nope") == {}


def test_newest_file_wins_for_same_beat(tmp_path):
    old, new = tmp_path / "flow_s2_a.mp4", tmp_path / "flow_s2_b.mp4"
    old.write_bytes(b"1")
    new.write_bytes(b"2")
    import os
    os.utime(old, (1, 1))
    assert flow_slot.find_flow_clips(tmp_path)[2] == new


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
def test_extract_frames_counts_and_rejects_bad_input(tmp_path):
    clip = tmp_path / "flow_s1_t.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=320x240:rate=30:duration=2",
                    "-pix_fmt", "yuv420p", str(clip)], check=True)
    n = flow_slot.extract_frames(clip, tmp_path / "f1", seconds=1.0)
    assert 29 <= n <= 31
    with pytest.raises(ValueError):
        flow_slot.extract_frames(clip, tmp_path / "f1", seconds=0)
    broken = tmp_path / "flow_s2_broken.mp4"
    broken.write_bytes(b"not a video")
    with pytest.raises(RuntimeError):
        flow_slot.extract_frames(broken, tmp_path / "f2", seconds=1.0)
