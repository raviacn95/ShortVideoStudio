from __future__ import annotations

import json
import math
import struct
import wave
from pathlib import Path

from studio.assemble.ass import build_ass, reveal_times
from studio.assemble.bed import mix_filters
from studio.assemble.render import duck_or_static, export_wh, grain_vf, whoosh_enabled, _exports
from studio.cli import main
from studio.ffmpeg import run

ROOT = Path(__file__).resolve().parents[1]
CONFIGS = str(ROOT / "configs")


def _cli(tmp_path: Path, monkeypatch, argv: list[str]) -> int:
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    return main(["--configs", CONFIGS, *argv])


def _tone(path: Path, seconds: float = 3.0) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    sr = 24000
    n = int(seconds * sr)
    with wave.open(str(path), "w") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sr)
        frames = bytearray()
        for i in range(n):
            sample = int(8000 * math.sin(2 * math.pi * 220 * i / sr))
            frames += struct.pack("<h", sample)
        handle.writeframes(bytes(frames))


def _job(tmp_path: Path, monkeypatch) -> str:
    assert _cli(tmp_path, monkeypatch, ["new", "--topic", "assemble preview"]) == 0
    jobs = list((tmp_path / "jobs").iterdir())
    assert len(jobs) == 1
    job = jobs[0]
    beats = [
        {"id": 0, "role": "hook", "line": "Stop guessing now", "duration": 1.5, "visual_prompt": "office", "camera": "close-up", "emotion": "curious"},
        {"id": 1, "role": "cta", "line": "Follow for the next one", "duration": 1.5, "visual_prompt": "office", "camera": "wide", "emotion": "warm"},
    ]
    script = {
        "hook": {"text": "Stop guessing now", "duration": 1.5},
        "beats": beats,
        "cta": "Follow for the next one",
        "hashtags": ["#jobsearch", "#careertips"],
        "cover_text": "Stop guessing",
        "disclosure": "AI-generated",
    }
    (job / "script.json").write_text(json.dumps(script), encoding="utf-8")
    words = [
        {"word": "Stop", "start": 0.10, "end": 0.40},
        {"word": "guessing", "start": 0.40, "end": 0.80},
        {"word": "now", "start": 0.80, "end": 1.20},
        {"word": "Follow", "start": 1.50, "end": 1.80},
        {"word": "for", "start": 1.80, "end": 2.00},
        {"word": "the", "start": 2.00, "end": 2.20},
        {"word": "next", "start": 2.20, "end": 2.50},
        {"word": "one", "start": 2.50, "end": 2.80},
    ]
    audio = job / "audio"
    audio.mkdir()
    _tone(audio / "voice.wav", 3.0)
    (audio / "voice_words.json").write_text(json.dumps({"words": words}), encoding="utf-8")
    (audio / "voice_meta.json").write_text(json.dumps({"ai_generated": True, "provider": "mock"}), encoding="utf-8")
    clips = job / "clips"
    clips.mkdir()
    (clips / "avatar_meta.json").write_text(json.dumps({"ai_generated": True, "disclosure": "AI-generated"}), encoding="utf-8")
    for beat in beats:
        run(["-f", "lavfi", "-i", f"color=c=0x224466:s=360x640:d={beat['duration']}:r=30", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", str(clips / f"{beat['id']:02d}.mp4")])
    return job.name


def test_caption_not_before_speech() -> None:
    words = [
        {"word": "Stop", "start": 0.10, "end": 0.40},
        {"word": "guessing", "start": 0.40, "end": 0.80},
        {"word": "now", "start": 0.80, "end": 1.20},
    ]
    brand = {"captions": {"size": 72, "color": "#FFFFFF", "highlight": "#FFD400", "stroke": "#0F0F14", "stroke_width": 6, "words_min": 3, "words_max": 5, "max_lines": 2}, "safe_zone": {"top": 150, "bottom": 150, "sides": 60}}
    shown = dict(reveal_times(build_ass(words, 1080, 1920, brand, "Arial")))
    assert shown
    for word in words:
        assert shown[word["word"]] >= word["start"] - 0.001


def test_music_without_license_is_never_used(tmp_path: Path, monkeypatch) -> None:
    job = _job(tmp_path, monkeypatch)
    music = tmp_path / "assets" / "music"
    music.mkdir(parents=True)
    _tone(music / "sneaky.wav", 0.4)
    rc = _cli(tmp_path, monkeypatch, ["assemble", "--job", job, "--quality", "draft"])
    assert rc == 0
    log = (tmp_path / "jobs" / job / "run.log").read_text(encoding="utf-8")
    assert "media_skipped" in log and "sneaky.wav" in log and "license" in log
    meta = json.loads((tmp_path / "jobs" / job / "assemble_meta.json").read_text(encoding="utf-8"))
    assert meta.get("music") != "sneaky.wav"


def test_assemble_spec(tmp_path: Path, monkeypatch) -> None:
    job = _job(tmp_path, monkeypatch)
    assert _cli(tmp_path, monkeypatch, ["assemble", "--job", job, "--quality", "draft"]) == 0
    folder = tmp_path / "jobs" / job
    final = folder / "final.mp4"
    assert final.is_file() and final.stat().st_size < 90 * 1024 * 1024
    assert (folder / "cover.jpg").stat().st_size > 32
    caption = (folder / "caption.txt").read_text(encoding="utf-8")
    assert caption.splitlines()[0] == "Stop guessing now"
    assert caption.strip().endswith("AI-generated")
    pack = json.loads((folder / "distribution.json").read_text(encoding="utf-8"))
    assert pack["platforms"]["youtube"]["lufs"] == -14
    assert pack["platforms"]["instagram"]["lufs"] == -16
    assert pack["platforms"]["youtube"]["posted"] is False
    assert (folder / "final-youtube.mp4").is_file()
    assert (folder / "final-instagram.mp4").is_file()
    assert (folder / "thumbnail.jpg").is_file()
    probe = __import__("subprocess").run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,codec_name,avg_frame_rate", "-of", "json", str(final)],
        check=True, capture_output=True, text=True,
    )
    stream = json.loads(probe.stdout)["streams"][0]
    assert stream["codec_name"] == "h264"
    assert (stream["width"], stream["height"]) == (540, 960)
    num, den = stream["avg_frame_rate"].split("/")
    assert abs(int(num) / int(den) - 30) < 0.2
    loud = __import__("subprocess").run(
        ["ffmpeg", "-i", str(final), "-af", "loudnorm=print_format=json", "-f", "null", "-"],
        check=False, capture_output=True, text=True,
    )
    blob = loud.stderr[loud.stderr.rfind("{") : loud.stderr.rfind("}") + 1]
    measured = float(json.loads(blob)["input_i"])
    assert abs(measured - (-14)) <= 1.5
    meta = json.loads((folder / "assemble_meta.json").read_text(encoding="utf-8"))
    assert meta["grain"] is False
    assert meta["whoosh"] is False
    assert meta["duck"] in {"sidechain", "static"}
    assert (folder / "final-square.mp4").is_file()
    assert (folder / "final-wide.mp4").is_file()
    square = _wh(folder / "final-square.mp4")
    wide = _wh(folder / "final-wide.mp4")
    assert square == (540, 540)
    assert wide == (960, 540)


def _wh(path: Path) -> tuple[int, int]:
    probe = __import__("subprocess").run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "json", str(path)],
        check=True, capture_output=True, text=True,
    )
    stream = json.loads(probe.stdout)["streams"][0]
    return int(stream["width"]), int(stream["height"])


def test_sidechain_graph_and_duck_fallback(monkeypatch) -> None:
    filters = mix_filters(3, "loudnorm=I=-14:TP=-1.5:LRA=11", -22, -30, music=True, sfx=False, ambience=False, sidechain=True, whoosh_cuts=[])
    blob = " ".join(filters)
    assert "sidechaincompress" in blob
    assert "makeup=8" in blob
    assert "loudnorm=I=-14" in blob
    assert "volume=-22.0dB" not in blob
    static = " ".join(mix_filters(3, "anull", -22, -30, music=True, sfx=False, ambience=False, sidechain=False, whoosh_cuts=[1.2]))
    assert "sidechaincompress" not in static
    assert "volume=-22.0dB" in static
    assert "adelay=" in static

    def fail_sidechain(args: list[str]) -> None:
        if any("sidechaincompress" in part for part in args):
            raise __import__("subprocess").CalledProcessError(1, args)

    monkeypatch.setattr("studio.assemble.render.run", fail_sidechain)
    assert duck_or_static(["sidechaincompress"], ["volume=-22dB"]) == "static"


def test_whoosh_follows_the_switch_on_a_final() -> None:
    assert whoosh_enabled("final", True, False) is True
    assert whoosh_enabled("final", False, True) is False
    assert whoosh_enabled("final", None, False) is False
    assert whoosh_enabled("draft", True, True) is False


def test_grain_off_in_draft() -> None:
    assert grain_vf("draft", 0.04, True) == ""
    assert grain_vf("final", 0.04, False) == ""
    assert grain_vf("final", 0.04, True).startswith(",noise=alls=")


def test_exports_skip_when_the_file_is_already_fresh(tmp_path: Path, monkeypatch) -> None:
    final = tmp_path / "final.mp4"
    final.write_bytes(b"master")
    square = tmp_path / "final-square.mp4"
    square.write_bytes(b"square-ok")
    os_utime = __import__("os").utime
    os_utime(final, (1_700_000_000, 1_700_000_000))
    os_utime(square, (1_700_000_100, 1_700_000_100))
    called: list[list[str]] = []

    def record(args: list[str]) -> None:
        called.append(args)
        Path(args[-1]).write_bytes(b"wide")

    monkeypatch.setattr("studio.assemble.render.run", record)
    assert export_wh("square", 1080, 1920) == (1080, 1080)
    assert export_wh("wide", 1080, 1920) == (1920, 1080)
    _exports(final, tmp_path, ["square", "wide"], 540, 960)
    assert all("final-square.mp4" not in arg for arg in (" ".join(args) for args in called))
    assert any("final-wide.mp4" in arg for arg in (" ".join(args) for args in called))


def test_pop_captions_are_centred_upper_and_settle_after_each_word() -> None:
    words = [
        {"word": "Round", "start": 0.10, "end": 0.40},
        {"word": "windows", "start": 0.40, "end": 0.80},
        {"word": "win", "start": 1.50, "end": 1.90},
    ]
    brand = {"captions": {"size": 92, "words_min": 2, "words_max": 2, "max_lines": 1, "uppercase": True, "position": 0.64}, "safe_zone": {}}
    ass = build_ass(words, 1080, 1920, brand, "Arial")
    dialogue = [line for line in ass.splitlines() if line.startswith("Dialogue: 0")]
    assert r"\an5\pos(540,1228)" in dialogue[0] and "ROUND" in dialogue[0] and "Round" not in dialogue[0]
    assert dialogue[0].count(r"\t(") == 3  # two reveals + the first word settling when the second starts
    shown = dict(reveal_times(ass))
    assert all(shown[w["word"].upper()] >= w["start"] - 0.001 for w in words)
    assert dialogue[0].split(",")[2] == "0:00:01.15"  # held through the pause, never past the next group
