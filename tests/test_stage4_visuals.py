from __future__ import annotations

import json
import sys
from pathlib import Path

from studio.cli import main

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


def test_doctor_placement(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    rc = main(["--configs", CONFIGS, "doctor"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "stage story: story_local=local" in out
    assert "provider tts_basic=local" in out
    assert "provider kenburns=local" in out
    assert "provider mock=local" in out
    assert "provider tts_clone=remote" in out
    assert "provider wan=remote" in out
    assert "provider ltx=remote" in out
    assert "tts_clone remote-only" in out


def test_no_local_torch() -> None:
    import adapters.kenburns  # noqa: F401
    import adapters.ltx  # noqa: F401
    import adapters.wan  # noqa: F401
    import studio.visuals.bundle  # noqa: F401

    assert "torch" not in sys.modules


def test_kenburns_dry_run(tmp_path: Path, monkeypatch) -> None:
    assert _run(tmp_path, monkeypatch, ["story", "--dry-run", "--topic", "ats keywords that beat filters"]) == 0
    job = _job(tmp_path)
    assert _run(tmp_path, monkeypatch, ["visuals", "--job", job, "--dry-run", "--provider", "kenburns", "--force"]) == 0
    man = json.loads((tmp_path / "jobs" / job / "clips" / "manifest.json").read_text(encoding="utf-8"))
    assert man["provider"] == "kenburns"
    assert man["scenes"]
    clip = tmp_path / "jobs" / job / "clips" / man["scenes"][0]["file"]
    assert clip.is_file() and clip.stat().st_size > 32


def test_export_import(tmp_path: Path, monkeypatch) -> None:
    assert _run(tmp_path, monkeypatch, ["story", "--dry-run", "--topic", "ats keywords that beat filters"]) == 0
    job = _job(tmp_path)
    assert _run(tmp_path, monkeypatch, ["visuals", "export", "--job", job, "--dry-run"]) == 0
    bundle = tmp_path / "jobs" / job / "remote" / "bundle"
    scenes = json.loads((bundle / "scenes.json").read_text(encoding="utf-8"))
    incoming = tmp_path / "remote_out"
    incoming.mkdir()
    rows = []
    for sc in scenes:
        name = f"{int(sc['id']):02d}.mp4"
        (incoming / name).write_bytes(b"\x00\x00fake")
        rows.append({"id": sc["id"], "file": name, "seed": sc["seed"], "prompt_hash": sc["prompt_hash"], "duration": sc["duration"]})
    (incoming / "manifest.json").write_text(json.dumps({"provider": "wan", "scenes": rows}), encoding="utf-8")
    assert _run(tmp_path, monkeypatch, ["visuals", "import", "--job", job, "--from", str(incoming)]) == 0
    imported = json.loads((tmp_path / "jobs" / job / "clips" / "manifest.json").read_text(encoding="utf-8"))
    assert imported["status"] == "imported"


def test_stock_stops_without_pexels_key(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    assert _run(tmp_path, monkeypatch, ["story", "--dry-run", "--topic", "ats keywords that beat filters"]) == 0
    job = _job(tmp_path)
    rc = _run(tmp_path, monkeypatch, ["visuals", "--job", job, "--provider", "stock", "--force"])
    assert rc == 1
    log = (tmp_path / "jobs" / job / "run.log").read_text(encoding="utf-8")
    assert "PEXELS_API_KEY" in log


def test_higgsfield_stops_without_key(tmp_path: Path, monkeypatch) -> None:
    secret = "hf_secret_do_not_log"
    monkeypatch.delenv("HIGGSFIELD_API_KEY_ID", raising=False)
    monkeypatch.setenv("HIGGSFIELD_API_KEY_SECRET", secret)
    assert _run(tmp_path, monkeypatch, ["story", "--dry-run", "--topic", "ats keywords that beat filters"]) == 0
    job = _job(tmp_path)
    rc = _run(tmp_path, monkeypatch, ["visuals", "--job", job, "--provider", "higgsfield", "--force"])
    assert rc == 1
    log = (tmp_path / "jobs" / job / "run.log").read_text(encoding="utf-8")
    assert "HIGGSFIELD_API_KEY_ID" in log
    assert secret not in log
    assert "Not called" in log


def test_banana_stamp_skips_without_the_word(tmp_path: Path) -> None:
    from studio.visuals.prop import stamp_gag

    still = tmp_path / "00.jpg"
    still.write_bytes(b"not-an-image")
    assert stamp_gag(still, "photoreal baby in a high chair", 0) == still


def test_banana_png_is_yellow(tmp_path: Path) -> None:
    from studio.visuals.lift import _write_png
    from studio.visuals.prop import _banana

    dest = tmp_path / "banana.png"
    w, h, rgba = _banana()
    _write_png(dest, w, h, rgba)
    assert dest.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    yellow = sum(1 for i in range(0, len(rgba), 4) if rgba[i] > 200 and rgba[i + 1] > 180 and rgba[i + 2] < 120 and rgba[i + 3] > 200)
    assert yellow > 400


def test_pollinations_prompt_is_photoreal() -> None:
    import re

    from adapters.pollinations import _prompt

    text = _prompt({"visual_prompt": "warm paper-cutout bedroom", "line": "x"}, {"bible": {"character": "one boy"}})
    assert "Photoreal" in text and "paper-cutout" not in text and "one boy" in text
    wait = re.search(r"retry after (\d+)", "retry after 44s")
    assert wait is not None and int(wait.group(1)) + 1 == 45


def test_omni_reads_inline_video() -> None:
    import base64

    from adapters.veo import _prompt, _video_bytes

    raw = base64.b64encode(b"mp4bytes").decode()
    got = _video_bytes({"steps": [{"type": "model_output", "content": [{"type": "video", "data": raw}]}]}, "k")
    assert got == b"mp4bytes"
    text = _prompt({"visual_prompt": "warm paper-cutout bedroom", "duration": 3.6, "line": "x"}, {"bible": {"character": "one boy"}})
    assert "Photoreal" in text and "paper-cutout" not in text and "one boy" in text


def test_veo_and_kling_stop_without_key(tmp_path: Path, monkeypatch) -> None:
    secret = "veo_kling_secret_do_not_log"
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("KLING_API_KEY", raising=False)
    assert _run(tmp_path, monkeypatch, ["story", "--dry-run", "--topic", "ats keywords that beat filters"]) == 0
    job = _job(tmp_path)
    rc = _run(tmp_path, monkeypatch, ["visuals", "--job", job, "--provider", "veo", "--force"])
    assert rc == 1
    log = (tmp_path / "jobs" / job / "run.log").read_text(encoding="utf-8")
    assert "GEMINI_API_KEY" in log and "Veo and Kling were not called" in log and secret not in log
    monkeypatch.setenv("GEMINI_API_KEY", secret)
    monkeypatch.delenv("KLING_API_KEY", raising=False)
    rc = _run(tmp_path, monkeypatch, ["visuals", "--job", job, "--provider", "kling", "--force"])
    assert rc == 1
    log = (tmp_path / "jobs" / job / "run.log").read_text(encoding="utf-8")
    assert "KLING_API_KEY" in log and "Veo and Kling were not called" in log and secret not in log


def test_pixlr_stops_without_token(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("PIXLR_TOKEN", raising=False)
    monkeypatch.delenv("PIXLR_COOKIE", raising=False)
    assert _run(tmp_path, monkeypatch, ["story", "--dry-run", "--topic", "ats keywords that beat filters"]) == 0
    job = _job(tmp_path)
    rc = _run(tmp_path, monkeypatch, ["visuals", "--job", job, "--provider", "pixlr", "--force"])
    assert rc == 1
    log = (tmp_path / "jobs" / job / "run.log").read_text(encoding="utf-8")
    assert "PIXLR_TOKEN" in log
    assert "/api/aif/generate" in log


def test_wan_hf_falls_back_without_leaking_token(tmp_path: Path, monkeypatch) -> None:
    from studio.pipeline import FatalStageError
    from adapters.wan_hf import refuse_upload

    secret = "hf_test_token_do_not_log"
    monkeypatch.setenv("HF_TOKEN", secret)
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    try:
        refuse_upload({"image": "face.png"})
        raise AssertionError("image upload was accepted")
    except FatalStageError as exc:
        assert "refuses" in str(exc)

    def boom(prompt: str, token: str | None) -> str:
        raise TimeoutError(f"No GPU {token}")

    monkeypatch.setattr("adapters.wan_hf._call_space", boom)
    assert _run(tmp_path, monkeypatch, ["story", "--dry-run", "--topic", "ats keywords that beat filters"]) == 0
    job = _job(tmp_path)
    assert _run(tmp_path, monkeypatch, ["visuals", "--job", job, "--adapter", "wan_hf", "--force"]) == 0
    log = (tmp_path / "jobs" / job / "run.log").read_text(encoding="utf-8")
    man = json.loads((tmp_path / "jobs" / job / "clips" / "manifest.json").read_text(encoding="utf-8"))
    assert secret not in log
    assert "kenburns" in log
    assert man["provider"] == "kenburns"
    assert (tmp_path / "jobs" / job / "clips" / man["scenes"][0]["file"]).is_file()


def test_wan_is_remote_only(tmp_path: Path, monkeypatch) -> None:
    assert _run(tmp_path, monkeypatch, ["story", "--dry-run", "--topic", "ats keywords that beat filters"]) == 0
    job = _job(tmp_path)
    rc = _run(tmp_path, monkeypatch, ["visuals", "--job", job, "--provider", "wan", "--force"])
    assert rc == 1
    log = (tmp_path / "jobs" / job / "run.log").read_text(encoding="utf-8")
    assert "remote-only" in log
