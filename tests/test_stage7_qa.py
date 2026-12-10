from __future__ import annotations

import contextlib
import io
import json
import math
import struct
import wave
from pathlib import Path

import pytest

from studio.cli import main
from studio.ffmpeg import run
from studio.pipeline import FatalStageError
from studio.qa.approve import assert_publishable

ROOT = Path(__file__).resolve().parents[1]
CONFIGS = str(ROOT / "configs")
BEATS = [
    {"id": 0, "role": "hook", "line": "Stop guessing now", "duration": 1.2},
    {"id": 1, "role": "tension", "line": "Most people skip this", "duration": 3.5},
    {"id": 2, "role": "escalation", "line": "One proof beats adjectives", "duration": 3.5},
    {"id": 3, "role": "payoff", "line": "Save the post and try it", "duration": 3.5},
    {"id": 4, "role": "cta", "line": "Follow for the next one", "duration": 3.8},
]
SPOKEN = " ".join(b["line"] for b in BEATS)


def _cli(tmp_path: Path, monkeypatch, argv: list[str]) -> int:
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    return main(["--configs", CONFIGS, *argv])


def _tone(path: Path, seconds: float) -> None:
    sr = 24000
    n = int(seconds * sr)
    with wave.open(str(path), "w") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sr)
        frames = bytearray()
        for i in range(n):
            frames += struct.pack("<h", int(6000 * math.sin(2 * math.pi * 220 * i / sr)))
        handle.writeframes(bytes(frames))


def _spoken(_path: Path, _limits: dict, _language: str = "en") -> str:
    return SPOKEN


def _job(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        assert main(["--configs", CONFIGS, "new", "--topic", "qa fixture"]) == 0
    job = tmp_path / "jobs" / buf.getvalue().strip().splitlines()[-1]
    total = sum(b["duration"] for b in BEATS)
    script = {
        "hook": {"text": "Stop guessing now", "duration": 1.2},
        "beats": BEATS,
        "cta": "Follow for the next one",
        "hashtags": ["#jobsearch", "#careertips"],
        "cover_text": "Stop guessing",
    }
    job.joinpath("script.json").write_text(json.dumps(script), encoding="utf-8")
    work = job / "qa_src"
    work.mkdir()
    parts = []
    colors = ["0x3366CC", "0xCC6633", "0x33AA66", "0xAA33AA", "0xE6C229"]
    for beat, color in zip(BEATS, colors, strict=True):
        part = work / f"{beat['id']}.mp4"
        d = beat["duration"]  # a sliding square keeps the hook moving (QA hook_motion)
        run(["-filter_complex", f"color=c={color}:s=540x960:d={d}:r=30[bg];color=c=white:s=200x200:d={d}:r=30[sq];[bg][sq]overlay=x='mod(t*720,340)':y=380", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", str(part)])
        parts.append(part)
    listing = work / "list.txt"
    listing.write_text("\n".join(f"file '{p.as_posix()}'" for p in parts), encoding="utf-8")
    silent = work / "silent.mp4"
    run(["-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(silent)])
    tone = work / "tone.wav"
    _tone(tone, total)
    run(["-i", str(silent), "-i", str(tone), "-map", "0:v", "-map", "1:a", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:v", "copy", "-c:a", "aac", "-shortest", str(job / "final.mp4")])
    (job / "caption.txt").write_text(
        "Stop guessing now\nMost people skip this\nOne proof beats adjectives\nSave the post and try it\nFollow for the next one\n#jobsearch #careertips\nAI-generated\n",
        encoding="utf-8",
    )
    (job / "audio").mkdir()
    (job / "audio" / "voice_meta.json").write_text(json.dumps({"ai_generated": True, "provider": "mock"}), encoding="utf-8")
    (job / "assemble_meta.json").write_text(json.dumps({"quality": "draft", "music": None, "sfx": None}), encoding="utf-8")
    return job


def test_qa_pass(tmp_path: Path, monkeypatch) -> None:
    job = _job(tmp_path, monkeypatch)
    monkeypatch.setattr("studio.qa.checks.transcribe", _spoken)
    rc = _cli(tmp_path, monkeypatch, ["qa", "--job", job.name])
    report = json.loads((job / "report.json").read_text(encoding="utf-8"))
    failed = [c for c in report["checks"] if not c["pass"]]
    assert rc == 0, failed
    assert report["verdict"] == "PASS", failed
    assert report["line"] == "PASS"
    assert (job / "report_v1.json").is_file()


def test_qa_fail_families(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("studio.qa.checks.transcribe", _spoken)
    spec = _job(tmp_path, monkeypatch)
    run(["-f", "lavfi", "-i", "color=c=red:s=320x240:d=2:r=30", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", str(spec / "final.mp4")])
    assert _cli(tmp_path, monkeypatch, ["qa", "--job", spec.name]) == 1
    assert json.loads((spec / "report.json").read_text(encoding="utf-8"))["checks"][0]["pass"] is False

    audio = _job(tmp_path, monkeypatch)
    muted = audio / "muted.mp4"
    run(["-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-i", str(audio / "final.mp4"), "-map", "1:v", "-map", "0:a", "-c:v", "copy", "-c:a", "aac", "-shortest", str(muted)])
    muted.replace(audio / "final.mp4")
    assert _cli(tmp_path, monkeypatch, ["qa", "--job", audio.name]) == 1
    assert json.loads((audio / "report.json").read_text(encoding="utf-8"))["line"] == "FIX(assemble)"

    words = _job(tmp_path, monkeypatch)
    monkeypatch.setattr("studio.qa.checks.transcribe", lambda *_a, **_k: "unrelated words about nothing")
    assert _cli(tmp_path, monkeypatch, ["qa", "--job", words.name]) == 1
    assert json.loads((words / "report.json").read_text(encoding="utf-8"))["line"] == "FIX(assemble)"

    monkeypatch.setattr("studio.qa.checks.transcribe", _spoken)
    frames = _job(tmp_path, monkeypatch)
    total = sum(b["duration"] for b in BEATS)
    tone = frames / "qa_src" / "tone.wav"
    run(["-f", "lavfi", "-i", f"color=c=black:s=540x960:d={total}:r=30", "-i", str(tone), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(frames / "final.mp4")])
    assert _cli(tmp_path, monkeypatch, ["qa", "--job", frames.name]) == 1
    assert json.loads((frames / "report.json").read_text(encoding="utf-8"))["line"] == "FIX(visuals)"

    blocked = _job(tmp_path, monkeypatch)
    (blocked / "caption.txt").write_text("Stop guessing now\nTaylor Swift\n#jobsearch\nAI-generated\n", encoding="utf-8")
    assert _cli(tmp_path, monkeypatch, ["qa", "--job", blocked.name]) == 1
    assert json.loads((blocked / "report.json").read_text(encoding="utf-8"))["line"].startswith("BLOCK")


def test_compliance_does_not_retry(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("studio.qa.checks.transcribe", _spoken)
    job = _job(tmp_path, monkeypatch)
    (job / "caption.txt").write_text("Stop guessing now\nTaylor Swift\n#jobsearch\nAI-generated\n", encoding="utf-8")
    assert _cli(tmp_path, monkeypatch, ["qa", "--job", job.name, "--fix"]) == 1
    report = json.loads((job / "report.json").read_text(encoding="utf-8"))
    assert report["verdict"] == "BLOCK"
    assert report["retries"] == []
    assert (job / "report_v1.json").is_file()
    assert not (job / "report_v2.json").exists()


def test_approve_requires_pass_and_hash(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("studio.qa.checks.transcribe", _spoken)
    job = _job(tmp_path, monkeypatch)
    (job / "report.json").write_text(json.dumps({"verdict": "FIX", "video_hash": "abc", "line": "FIX(assemble)"}), encoding="utf-8")
    assert _cli(tmp_path, monkeypatch, ["approve", job.name]) == 2
    assert _cli(tmp_path, monkeypatch, ["qa", "--job", job.name]) == 0
    assert _cli(tmp_path, monkeypatch, ["approve", job.name]) == 0
    final = job / "final.mp4"
    final.write_bytes(final.read_bytes() + b"\x00")
    assert _cli(tmp_path, monkeypatch, ["approve", job.name]) == 2
    with pytest.raises(FatalStageError):
        from studio.jobs import Job

        assert_publishable(Job(job.name, "t", "s", "reel", "draft", "done", "", job, {}))
