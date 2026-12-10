"""QA gates from references/VIRAL_SHORTS_BIBLE.md section 7: script rules, hook motion, safe zone."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

from studio.ffmpeg import ffmpeg_bin
from studio.story.viral_rules import lint

HOOK_WINDOW_S = 2.0
HOOK_SAMPLE_FPS = 10
HOOK_W, HOOK_H = 90, 160   # tiny grey frames are enough to tell motion from a still


def _result(family: str, ok: bool, measured: Any, threshold: Any, fix: str | None) -> dict[str, Any]:
    return {"id": family, "family": family, "pass": ok, "measured": measured, "threshold": threshold, "fix_stage": fix, "reason": "" if ok else family}


def script_rules(job_dir: Path, fix: str | None) -> dict[str, Any]:
    """Hard: no branded / "did you know" opener, no spoken jargon. Soft rules are reported only."""
    try:
        script = json.loads((job_dir / "script.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        script = {}
    lines = [str(b.get("line") or "") for b in script.get("beats") or []]
    issues = lint(lines)
    hard = [f"{i.rule}@{i.line}: {i.message}" for i in issues if i.hard]
    soft = [f"{i.rule}@{i.line}: {i.message}" for i in issues if not i.hard]
    return _result("script_rules", not hard, {"hard": hard, "soft": soft}, {"hard_issues": 0}, fix)


def hook_motion(video: Path, min_delta: float, fix: str | None) -> dict[str, Any]:
    """Mean frame-to-frame change over the first 2 s: a still or slideshow hook scores near 0."""
    import numpy as np

    proc = subprocess.run(
        [ffmpeg_bin(), "-v", "error", "-t", str(HOOK_WINDOW_S), "-i", str(video),
         "-vf", f"fps={HOOK_SAMPLE_FPS},scale={HOOK_W}:{HOOK_H},format=gray", "-f", "rawvideo", "-"],
        capture_output=True,
    )
    frames = np.frombuffer(proc.stdout, dtype=np.uint8)
    n = frames.size // (HOOK_W * HOOK_H)
    if proc.returncode != 0 or n < 2:
        return _result("hook_motion", False, {"frames": n}, {"min_delta": min_delta}, fix)
    stack = frames[: n * HOOK_W * HOOK_H].reshape(n, HOOK_H, HOOK_W).astype(np.float32)
    deltas = np.abs(np.diff(stack, axis=0)).mean(axis=(1, 2))
    still = int((deltas < min_delta * 0.25).sum())  # sampled steps with no visible change at all
    score = round(float(deltas.mean()), 2)
    return _result("hook_motion", score >= min_delta and still <= 2, {"mean_delta": score, "still_steps": still}, {"min_delta": min_delta, "max_still_steps": 2}, fix)


_POS = re.compile(r"\\pos\((\d+),(\d+)\)")


def safe_zone(ass_path: Path, box: dict[str, Any], fix: str | None) -> dict[str, Any]:
    """Caption anchor and side margins stay inside the 1080x1920 caption box (scaled to the render)."""
    if not box:
        return _result("safe_zone", True, {"skipped": True}, {}, fix)
    if not ass_path.is_file():  # no burned-in captions to place (e.g. a clip job): nothing to check
        return _result("safe_zone", True, {"skipped": "no captions.ass"}, box, fix)
    text = ass_path.read_text(encoding="utf-8")
    res = dict(re.findall(r"^PlayRes([XY]): (\d+)", text, re.M))
    width, height = int(res.get("X", 1080)), int(res.get("Y", 1920))
    sx, sy = width / 1080, height / 1920
    style = next((line for line in text.splitlines() if line.startswith("Style: Caption,")), "")
    parts = style.split(",")
    margins = (int(parts[19]), int(parts[20])) if len(parts) > 21 else (0, 0)
    anchors = [(int(x), int(y)) for line in text.splitlines() if line.startswith("Dialogue: 0,") for x, y in _POS.findall(line)]
    x0, x1, y0, y1 = (float(box[k]) for k in ("x0", "x1", "y0", "y1"))
    bad = [a for a in anchors if not (x0 * sx <= a[0] <= x1 * sx and y0 * sy <= a[1] <= y1 * sy)]
    margins_ok = margins[0] >= int(x0 * sx) and margins[1] >= int((1080 - x1) * sx)
    ok = margins_ok and not bad
    return _result("safe_zone", ok, {"margins": list(margins), "anchors_outside": len(bad), "anchors": len(anchors)}, box, fix)


LOOP_LEAD_MAX_S = 0.1
LOOP_TAIL_MAX_S = 0.2   # 0.15 s target plus one frame of encoder rounding


def loop_seam(job_dir: Path, duration: float, enabled: bool, fix: str | None) -> dict[str, Any]:
    """Speech starts within 0.1 s and the video ends within ~0.15 s of the last word (loop series only)."""
    if not enabled:
        return _result("loop_seam", True, {"skipped": True}, {}, fix)
    try:
        words = json.loads((job_dir / "audio" / "voice_words.json").read_text(encoding="utf-8")).get("words") or []
    except (OSError, json.JSONDecodeError):
        words = []
    if not words or duration <= 0:
        return _result("loop_seam", False, {"words": len(words), "duration": duration}, {}, fix)
    lead, tail = float(words[0]["start"]), duration - float(words[-1]["end"])
    ok = lead <= LOOP_LEAD_MAX_S and tail <= LOOP_TAIL_MAX_S
    return _result("loop_seam", ok, {"lead_s": round(lead, 3), "tail_s": round(tail, 3)}, {"lead_max_s": LOOP_LEAD_MAX_S, "tail_max_s": LOOP_TAIL_MAX_S}, fix)
