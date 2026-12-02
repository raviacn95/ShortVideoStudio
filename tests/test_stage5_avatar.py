from __future__ import annotations

import json
from pathlib import Path

from studio.assemble.caption import ai_caption_line
from studio.cli import main
from studio.ffmpeg import run

ROOT = Path(__file__).resolve().parents[1]
CONFIGS = str(ROOT / "configs")


def _run(tmp_path: Path, monkeypatch, argv: list[str]) -> int:
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    return main(["--configs", CONFIGS, *argv])


def _job(tmp_path: Path) -> str:
    jobs = list((tmp_path / "jobs").iterdir())
    assert len(jobs) == 1
    return jobs[0].name


def _story(tmp_path: Path, monkeypatch) -> str:
    assert _run(tmp_path, monkeypatch, ["story", "--dry-run", "--topic", "ats keywords that beat filters"]) == 0
    return _job(tmp_path)


def _voice_only_consent(tmp_path: Path) -> None:
    consents = tmp_path / "consents"
    consents.mkdir(parents=True, exist_ok=True)
    signed = consents / "host-signed.txt"
    signed.write_text("signed", encoding="utf-8")
    (consents / "host.json").write_text(json.dumps({
        "name": "host",
        "signer": "host",
        "date": "2026-10-09",
        "scope": "voice",
        "signed_file": signed.name,
    }), encoding="utf-8")
    face = tmp_path / "assets" / "avatars" / "host"
    face.mkdir(parents=True)
    (face / "face.png").write_bytes(b"\x89PNG\r\n\x1a\n")


def test_avatar_mock_dry_run(tmp_path: Path, monkeypatch) -> None:
    job = _story(tmp_path, monkeypatch)
    assert _run(tmp_path, monkeypatch, ["avatar", "--job", job, "--dry-run", "--adapter", "mock", "--force"]) == 0
    meta = json.loads((tmp_path / "jobs" / job / "clips" / "avatar_meta.json").read_text(encoding="utf-8"))
    assert meta["adapter"] == "mock"
    assert meta["ai_generated"] is True
    assert {s["role"] for s in meta["scenes"]} <= {"hook", "cta"}
    assert meta["scenes"]
    clip = tmp_path / "jobs" / job / "clips" / meta["scenes"][0]["file"]
    assert clip.is_file() and clip.stat().st_size > 64
    assert ai_caption_line(tmp_path / "jobs" / job) == "AI-generated"


def test_likeness_scope_required(tmp_path: Path, monkeypatch) -> None:
    job = _story(tmp_path, monkeypatch)
    _voice_only_consent(tmp_path)
    rc = _run(tmp_path, monkeypatch, ["avatar", "--job", job, "--adapter", "lipsync_remote", "--profile", "host", "--force"])
    assert rc == 1
    log = (tmp_path / "jobs" / job / "run.log").read_text(encoding="utf-8")
    assert "likeness" in log


def test_export_import_and_fallback(tmp_path: Path, monkeypatch) -> None:
    job = _story(tmp_path, monkeypatch)
    assert _run(tmp_path, monkeypatch, ["avatar", "export", "--job", job]) == 0
    bundle = tmp_path / "jobs" / job / "remote" / "avatar_bundle"
    scenes = json.loads((bundle / "scenes.json").read_text(encoding="utf-8"))
    good = tmp_path / "good_clips"
    good.mkdir()
    rows = []
    for sc in scenes:
        name = f"avatar_{int(sc['id']):02d}.mp4"
        dur = float(sc["duration"])
        run(["-f", "lavfi", "-i", f"color=c=0x446688:s=360x640:d={dur:.3f}:r=8", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", str(good / name)])
        rows.append({"id": sc["id"], "file": name, "duration": dur, "start": sc["start"], "end": sc["end"], "role": sc["role"]})
    (good / "manifest.json").write_text(json.dumps({"scenes": rows, "consent_hash": "abc"}), encoding="utf-8")
    assert _run(tmp_path, monkeypatch, ["avatar", "import", "--job", job, "--from", str(good)]) == 0
    meta = json.loads((tmp_path / "jobs" / job / "clips" / "avatar_meta.json").read_text(encoding="utf-8"))
    assert meta["ai_generated"] is True
    assert all(s["source"] == "lipsync_remote" for s in meta["scenes"])

    bad = tmp_path / "bad_clips"
    bad.mkdir()
    bad_rows = []
    for sc in scenes:
        name = f"avatar_{int(sc['id']):02d}.mp4"
        (bad / name).write_bytes(b"not-a-video")
        bad_rows.append({"id": sc["id"], "file": name, "duration": sc["duration"], "start": sc["start"], "end": sc["end"], "role": sc["role"]})
    (bad / "manifest.json").write_text(json.dumps({"scenes": bad_rows}), encoding="utf-8")
    assert _run(tmp_path, monkeypatch, ["avatar", "import", "--job", job, "--from", str(bad)]) == 0
    fallen = json.loads((tmp_path / "jobs" / job / "clips" / "avatar_meta.json").read_text(encoding="utf-8"))
    assert fallen["adapter"] == "none"
    assert all(s["source"] == "none" for s in fallen["scenes"])
