"""Watch a video the way claude-video does, local-only (MIT).

Pin: vendor/claude-video @ 03ceb42f7fa2c4439aca01752118044baabffb8f (v0.3.2, skills/watch)
Repo: https://github.com/bradautomates/claude-video

`watch.py` samples frames and a transcript from a URL or file so an agent can look at them. Its default engine
uploads the video to Google Gemini, and its Whisper step posts audio to Groq or OpenAI. Both cost money and
send the user's material off the machine, so this module never builds them:
  * the command always carries `--engine local` (frames are read here, nothing is uploaded);
  * speech is `--no-whisper` unless the caller asks `transcribe=True`, then `--whisper whisperx` (a local
    model; run its `setup.py --backend whisperx` once yourself);
  * the child environment drops GEMINI/GROQ/OPENAI keys, so a stray config cannot switch an engine on.
`.agents/skills/watch` is the repo's own adapted skill and is untouched; the original lives beside it as
`.agents/skills/claude-video-watch`.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "vendor" / "claude-video" / "skills" / "watch" / "scripts"
PIN = "03ceb42f7fa2c4439aca01752118044baabffb8f"
CREDIT = "Video reading: claude-video by bradautomates (MIT)"
DETAILS = ("transcript", "efficient", "balanced", "token-burner")
CLOUD_KEYS = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GROQ_API_KEY", "OPENAI_API_KEY")
TIMEOUT_S = 900


def watch_command(source: str, out_dir: Path, *, detail: str = "balanced", max_frames: int | None = None,
                  start: str | None = None, end: str | None = None, transcribe: bool = False,
                  python: str | None = None) -> list[str]:
    if detail not in DETAILS:
        raise ValueError(f"claude-video detail {detail!r} not in {DETAILS}")
    cmd = [python or sys.executable, str(SCRIPTS / "watch.py"), source, "--engine", "local",
           "--detail", detail, "--out-dir", str(out_dir)]
    cmd += ["--whisper", "whisperx"] if transcribe else ["--no-whisper"]
    if max_frames:
        cmd += ["--max-frames", str(int(max_frames))]
    if start:
        cmd += ["--start", start]
    if end:
        cmd += ["--end", end]
    return cmd


def clean_env(env: dict[str, str] | None = None) -> dict[str, str]:
    """Environment for the child process with every cloud key removed."""
    return {key: value for key, value in (env if env is not None else os.environ).items() if key not in CLOUD_KEYS}


def ready() -> list[str]:
    """What is missing before a watch can run. Empty means ready."""
    return [] if (SCRIPTS / "watch.py").is_file() else [f"vendor/claude-video not cloned at {PIN}"]


def watch(source: str, out_dir: Path, **options: Any) -> Path:
    """Run a local watch and return the report path; raises on a failed run."""
    missing = ready()
    if missing:
        raise FileNotFoundError("; ".join(missing))
    out_dir.mkdir(parents=True, exist_ok=True)
    done = subprocess.run(watch_command(source, out_dir, **options), env=clean_env(), capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=TIMEOUT_S, check=False)
    if done.returncode != 0:
        raise RuntimeError(f"claude-video watch failed ({done.returncode}): {done.stderr.strip()[-400:]}")
    report = out_dir / "report.md"
    report.write_text(done.stdout, encoding="utf-8")
    return report


class ClaudeVideo:
    """Pipeline provider. Dry-run records the pin; a real run needs `watch_source` and always stays local."""

    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Any, stage: Any, ctx: Any) -> dict[str, str]:
        source = job.params.get("watch_source")
        if ctx.dry_run or not source:
            return {"claude_video": PIN}
        report = watch(str(source), job.dir / "watch", detail=str(job.params.get("watch_detail", "balanced")),
                       transcribe=bool(job.params.get("watch_transcribe", False)))
        return {"claude_video": report.name}
