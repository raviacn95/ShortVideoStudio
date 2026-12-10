"""Reverse-engineer how a video was made, with rea-video (Apache-2.0).

Pin: vendor/rea-video @ 93fd51cbeeeb21d4f1a6f0f77256fe816369a0cc
Repo: https://github.com/JuneYaooo/rea-video  (keep its NOTICE; skill docs are installed as .agents/skills/rea-video)

`decompose` splits a video into shots, judges how each was made (live action, AI video, 3D, code render...) and
writes VIDEO.md, report.html and breakdown.json. It is a research tool for studying other people's shorts, not a
producer. Three things in it cost bandwidth or send frames away, so each is off unless the job says yes:
  * model downloads: OCR, speech recognition and stem separation fetch ONNX models on first use
    (`--no-ocr --no-asr --no-speakers --no-stems` unless `rea_video_models_ok: true`);
  * the multimodal VLM that looks at frames is a remote API (`--no-vlm` unless `rea_video_vlm_ok: true`);
  * its report language defaults to Chinese, so English is requested (`--lang en`) unless the job says otherwise.
Only a video the user owns or may study should be passed in.
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "vendor" / "rea-video"
PIN = "93fd51cbeeeb21d4f1a6f0f77256fe816369a0cc"
CREDIT = "Video forensics: rea-video by JuneYaooo (Apache-2.0)"
REQUIRED = ("numpy", "cv2", "PIL", "yaml", "videomd", "onnxruntime")
MODEL_FLAGS = ("--no-ocr", "--no-asr", "--no-speakers", "--no-stems")
LEAN_FLAGS = ("--no-whole", "--no-survey", "--no-moments", "--no-packaging")
LANGS = ("en", "zh")
TIMEOUT_S = 3600


def missing_modules() -> list[str]:
    return [name for name in REQUIRED if importlib.util.find_spec(name) is None]


def ready() -> list[str]:
    """What is missing before a decompose can run. Empty means ready."""
    problems: list[str] = []
    if not (SRC / "rea_video" / "cli.py").is_file():
        problems.append(f"vendor/rea-video not cloned at {PIN}")
    absent = missing_modules()
    if absent:
        problems.append("pip install " + " ".join("opencv-python-headless" if m == "cv2" else "Pillow" if m == "PIL"
                                                   else "PyYAML" if m == "yaml" else m for m in absent))
    return problems


def decompose_command(video: Path, out_dir: Path, *, lang: str = "en", models_ok: bool = False,
                      vlm_ok: bool = False, python: str | None = None) -> list[str]:
    if lang not in LANGS:
        raise ValueError(f"rea-video lang {lang!r} not in {LANGS}")
    cmd = [python or sys.executable, "-m", "rea_video", "--lang", lang, "decompose", str(video), "-o", str(out_dir)]
    cmd += ["--vlm"] if vlm_ok else ["--no-vlm"]
    cmd += list(LEAN_FLAGS) if not vlm_ok else []
    cmd += [] if models_ok else list(MODEL_FLAGS)
    return cmd


def decompose(video: Path, out_dir: Path, **options: Any) -> Path:
    problems = ready()
    if problems:
        raise FileNotFoundError("; ".join(problems))
    if not video.is_file():
        raise FileNotFoundError(f"video not found: {video}")
    out_dir.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONPATH": str(SRC), "PYTHONIOENCODING": "utf-8"}
    done = subprocess.run(decompose_command(video, out_dir, **options), env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=TIMEOUT_S, check=False)
    if done.returncode != 0:
        raise RuntimeError(f"rea-video decompose failed ({done.returncode}): {done.stderr.strip()[-400:]}")
    return out_dir / "VIDEO.md"


class ReaVideo:
    """Pipeline provider. Dry-run records the pin; a real run needs `rea_video` (a file path) on the job."""

    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Any, stage: Any, ctx: Any) -> dict[str, str]:
        video = job.params.get("rea_video")
        if ctx.dry_run or not video:
            return {"rea_video": PIN}
        report = decompose(Path(str(video)), job.dir / "rea", lang=str(job.params.get("rea_video_lang", "en")),
                           models_ok=job.params.get("rea_video_models_ok") is True,
                           vlm_ok=job.params.get("rea_video_vlm_ok") is True)
        return {"rea_video": report.name}
