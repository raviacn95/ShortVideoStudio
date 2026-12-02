from __future__ import annotations

from pathlib import Path

from studio.cli import main

ROOT = Path(__file__).resolve().parents[1]
CONFIGS = str(ROOT / "configs")


def _run(tmp_path: Path, monkeypatch, argv: list[str]) -> int:
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    return main(["--configs", CONFIGS, *argv])


def test_stage1_dry_run(tmp_path: Path, monkeypatch) -> None:
    rc = _run(tmp_path, monkeypatch, ["run", "--dry-run", "--topic", "ats keywords that beat filters"])
    assert rc == 0
    jobs = list((tmp_path / "jobs").iterdir())
    assert len(jobs) == 1
    job_dir = jobs[0]
    for rel in ("script.json", "audio/voice.wav", "audio/voice_words.json", "audio/voice_meta.json", "clips/manifest.json", "final.mp4", "cover.jpg", "report.json", "publish.json"):
        path = job_dir / rel
        assert path.is_file() and path.stat().st_size > 0, rel
    assert not (job_dir / "clips" / "avatar.mp4").exists()
    rc2 = _run(tmp_path, monkeypatch, ["run", "--dry-run", "--resume"])
    assert rc2 == 0
    assert _run(tmp_path, monkeypatch, ["status"]) == 0
    assert _run(tmp_path, monkeypatch, ["list"]) == 0
    assert _run(tmp_path, monkeypatch, ["approve", job_dir.name]) == 2
