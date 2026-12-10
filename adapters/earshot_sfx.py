"""Optional CPU sound-effect source backed by the pinned Earshot CLI."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "vendor" / "earshot"
PIN = "7a7f7c5c70d4a763a1eca4b3666af7c77e313f97"
CLI = ENGINE / ".venv" / "Scripts" / "earshot.exe"

CUE_QUERIES = {
    "boom": "a short, low cinematic impact with a soft bass thump",
    "whoosh": "a short airy cinematic whoosh sweeping past",
    "riser": "a brief suspense riser that swells upward",
    "comic": "two springy cartoon boings, light and playful",
    "sparkle": "a brief bright sparkle chime",
    "heartbeat": "a soft double heartbeat thump",
    "bubbles": "small underwater bubbles popping",
    "shimmer": "a subtle shimmering high chime",
    "tick": "a short metallic clock tick",
    "laugh": "two playful rubbery boings with a quick pitch drop, no voice",
    "hook": "a short cinematic trailer impact with a low thump and airy tail",
}


def missing() -> list[str]:
    problems = []
    if not (ENGINE / "pyproject.toml").is_file():
        problems.append("vendor/earshot is missing")
    if not CLI.is_file():
        problems.append("Earshot base environment is not installed")
    if not shutil.which("ffmpeg"):
        problems.append("ffmpeg is not on PATH")
    return problems


def _env() -> dict[str, str]:
    env = os.environ.copy()
    cache = ENGINE / ".cache"
    env.update({
        "EARSHOT_HOME": str(cache),
        "EARSHOT_OFFLINE": "1",
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "NUMBA_CACHE_DIR": str(cache / "numba"),
    })
    return env


def make(query: str, output: Path, *, duration_s: float | None = None, timeout_s: float = 120) -> Path:
    """Generate one WAV with Earshot, offline, into the caller's chosen run folder."""
    problems = missing()
    if problems:
        raise RuntimeError("Earshot is unavailable: " + "; ".join(problems))
    query = " ".join(str(query).split())
    if not query or len(query) > 400:
        raise ValueError("sound description must contain 1 to 400 characters")
    output = Path(output).resolve()
    if output.suffix.lower() != ".wav":
        raise ValueError("Earshot output must use a .wav extension")
    output.parent.mkdir(parents=True, exist_ok=True)
    command = [str(CLI), "make", query, "-o", str(output)]
    if duration_s is not None:
        duration_s = float(duration_s)
        if not 0.25 <= duration_s <= 8:
            raise ValueError("sound duration must be between 0.25 and 8 seconds")
        command.extend(["--dur", f"{duration_s:.3f}"])
    result = subprocess.run(command, capture_output=True, text=True, timeout=timeout_s, env=_env(), check=False)
    if result.returncode or not output.is_file() or output.stat().st_size == 0:
        detail = (result.stderr or result.stdout or "no output file").strip()
        raise RuntimeError(f"Earshot failed to render {output.name}: {detail[-1200:]}")
    return output


def prepare_cue_samples(cues: Iterable[tuple[str, float, float]], output_dir: Path, *, timeout_s: float = 120) -> Path:
    """Render one reusable Earshot take per cue kind for studio.assemble.soundscape."""
    problems = missing()
    if problems:
        raise RuntimeError("Earshot is unavailable: " + "; ".join(problems))
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None
    durations: dict[str, float] = {}
    for kind, _start, length in cues:
        if kind in CUE_QUERIES:
            durations[kind] = max(durations.get(kind, 0.0), float(length))
    output_dir = Path(output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    for kind, length in durations.items():
        wav = make(CUE_QUERIES[kind], output_dir / f"{kind}.wav",
                   duration_s=max(0.4, min(4.0, length)), timeout_s=timeout_s)
        mp3 = output_dir / f"{kind}.mp3"
        subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(wav),
                        "-ac", "1", "-ar", "48000", "-codec:a", "libmp3lame", "-q:a", "4", str(mp3)],
                       check=True, capture_output=True, timeout=timeout_s)
        (output_dir / f"{kind}.license.json").write_text(json.dumps({
            "source": "generated locally by Leonxlnx/earshot",
            "source_repo": "https://github.com/Leonxlnx/earshot",
            "source_commit": PIN,
            "engine_license": "MIT",
            "output_terms": "free for any use, including commercial, without credit",
            "commercial_use": True,
            "credit_required": False,
        }, ensure_ascii=False, indent=2), encoding="utf-8")
    return output_dir
