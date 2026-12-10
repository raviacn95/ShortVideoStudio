from pathlib import Path

import pytest

from studio.qa.release_state import PENDING, mark_listened, write_release_candidate


def test_candidate_cannot_pass_itself(tmp_path: Path) -> None:
    video = tmp_path / "reel.mp4"
    video.write_bytes(b"frame")
    path = write_release_candidate(video, title="public record")
    data = __import__("json").loads(path.read_text(encoding="utf-8"))
    assert data["state"] == PENDING
    assert data["listened"] is False
    with pytest.raises(ValueError):
        mark_listened(video, "  ")
    mark_listened(video, "Ravi")
    passed = __import__("json").loads(path.read_text(encoding="utf-8"))
    assert passed["state"] == "passed"
    assert passed["reviewer"] == "Ravi"
    video.write_bytes(b"changed")
    with pytest.raises(ValueError):
        mark_listened(video, "Ravi")
