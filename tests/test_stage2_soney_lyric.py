from __future__ import annotations

import json
from pathlib import Path

from studio.cli import main

ROOT = Path(__file__).resolve().parents[1]
CONFIGS = str(ROOT / "configs")


def _run(tmp_path: Path, monkeypatch, argv: list[str]) -> int:
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    return main(["--configs", CONFIGS, *argv])


def _job_dir(tmp_path: Path) -> Path:
    jobs = list((tmp_path / "jobs").iterdir())
    assert len(jobs) == 1
    return jobs[0]


def test_soney_motion_comic_story(tmp_path: Path, monkeypatch) -> None:
    lyrics = tmp_path / "song.txt"
    lyrics.write_text("stars fall slow\nhold the night\nnever let go\n", encoding="utf-8")
    rc = _run(
        tmp_path,
        monkeypatch,
        [
            "story",
            "--dry-run",
            "--mode",
            "lyrics",
            "--series",
            "soney-do",
            "--topic",
            "Soney Do",
            "--lyrics-file",
            str(lyrics),
        ],
    )
    assert rc == 0
    job = _job_dir(tmp_path)
    script = json.loads((job / "script.json").read_text(encoding="utf-8"))
    assert script["format"] == "motion_comic_lyric"
    assert len(script["beats"]) == 8
    beat = script["beats"][0]
    assert beat.get("flux_prompt") and beat.get("ltx_prompt") and beat.get("typography")
    board = json.loads((job / "lyric_storyboard.json").read_text(encoding="utf-8"))
    assert board["workflow"] == "free_lyric" and len(board["scenes"]) == 8
    assert (job / "claude_lyric_prompt.md").exists()
