from __future__ import annotations

import json
import logging
import shutil
import subprocess
from pathlib import Path
from typing import Any

from studio.jobs import Job
from studio.pipeline import FatalStageError, RunContext

log = logging.getLogger("studio.avatar")
DRIFT_S = 0.12
INFINITETALK_PIN = "50aa0a94184315407a991ae804d9b58d6d311ba8"


def roles_for(ctx: RunContext, job: Job) -> list[str]:
    series = ctx.cfg.series_cfg(job.series)
    configured = ((series.get("avatar") or {}).get("roles")) or ctx.stage_cfg.options.get("roles") or ["hook", "cta"]
    return [str(r) for r in configured]


def target_beats(job: Job, roles: list[str]) -> list[dict[str, Any]]:
    script_path = job.dir / "script.json"
    if not script_path.is_file():
        raise FatalStageError("avatar: script.json missing; run story first")
    script = json.loads(script_path.read_text(encoding="utf-8"))
    cursor = 0.0
    picked = []
    for beat in script.get("beats") or []:
        dur = float(beat["duration"])
        if str(beat.get("role")) in roles:
            picked.append({**beat, "start": round(cursor, 3), "end": round(cursor + dur, 3)})
        cursor += dur
    return picked


def write_meta(job: Job, payload: dict[str, Any]) -> Path:
    path = job.dir / "clips" / "avatar_meta.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def export_avatar(job: Job, ctx: RunContext, *, adapter: str) -> Path:
    beats = target_beats(job, roles_for(ctx, job))
    root = job.dir / "remote" / "avatar_bundle"
    root.mkdir(parents=True, exist_ok=True)
    scenes = [
        {
            "id": int(b.get("id", i)),
            "role": b.get("role"),
            "start": b["start"],
            "end": b["end"],
            "duration": float(b["duration"]),
            "line": b.get("line"),
        }
        for i, b in enumerate(beats)
    ]
    meta = {
        "job_id": job.id,
        "adapter": adapter,
        "pin": INFINITETALK_PIN,
        "repo": "MeiGen-AI/InfiniteTalk",
        "quality": "draft" if not job.params.get("approved") else ctx.quality,
        "approved": bool(job.params.get("approved")),
        "profile": job.params.get("profile"),
        "scenes": scenes,
    }
    (root / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    (root / "scenes.json").write_text(json.dumps(scenes, indent=2), encoding="utf-8")
    audio = job.dir / "audio" / "voice.wav"
    if audio.is_file():
        shutil.copy2(audio, root / "voice.wav")
    return root


def probe_duration(path: Path) -> float | None:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe or not path.is_file() or path.stat().st_size < 64:
        return None
    try:
        out = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
            check=True,
            capture_output=True,
            text=True,
        )
        return float(out.stdout.strip())
    except (OSError, subprocess.CalledProcessError, ValueError):
        return None


def _frame_mean(path: Path, at: float) -> float | None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return None
    try:
        out = subprocess.run(
            [ffmpeg, "-ss", f"{at:.3f}", "-i", str(path), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
            check=True,
            capture_output=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    data = out.stdout
    if not data:
        return None
    return sum(data) / len(data)


def qc_scene(clip: Path, scene: dict[str, Any], words_path: Path, drift_s: float) -> list[str]:
    reasons: list[str] = []
    dur = probe_duration(clip)
    expected = float(scene["duration"])
    if dur is None:
        return ["unreadable clip"]
    delta = abs(dur - expected)
    if words_path.is_file():
        words = json.loads(words_path.read_text(encoding="utf-8")).get("words") or []
        window = [w for w in words if float(w["end"]) > float(scene["start"]) and float(w["start"]) < float(scene["end"])]
        if window:
            span = float(window[-1]["end"]) - float(window[0]["start"])
            delta = max(delta, abs(dur - span))
    if delta > drift_s:
        reasons.append(f"lip-sync drift {delta * 1000:.0f}ms")
    a = _frame_mean(clip, 0.0)
    b = _frame_mean(clip, min(0.2, max(dur - 0.05, 0.0)))
    if a is None or b is None:
        reasons.append("flicker: missing frames")
    elif a < 8 or b < 8:
        reasons.append("face warp or black frame")
    elif abs(a - b) > 80:
        reasons.append("flicker between frames")
    return reasons


def import_avatar(job: Job, src: Path, ctx: RunContext) -> dict[str, str]:
    src = src.resolve()
    manifest_path = src / "manifest.json"
    if not manifest_path.is_file():
        raise FatalStageError(f"avatar import: missing {manifest_path}")
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected_path = job.dir / "remote" / "avatar_bundle" / "scenes.json"
    expected = {int(s["id"]): s for s in json.loads(expected_path.read_text(encoding="utf-8"))} if expected_path.is_file() else {}
    drift = float(ctx.stage_cfg.options.get("drift_s", DRIFT_S))
    words = job.dir / "audio" / "voice_words.json"
    scenes_out: list[dict[str, Any]] = []
    clips = job.dir / "clips"
    clips.mkdir(parents=True, exist_ok=True)
    for item in data.get("scenes") or []:
        sid = int(item["id"])
        scene = {**expected.get(sid, {}), **item, "id": sid}
        if "duration" not in scene:
            raise FatalStageError(f"avatar import: scene {sid} missing duration")
        scene.setdefault("start", 0.0)
        scene.setdefault("end", float(scene["duration"]))
        src_file = src / str(item.get("file") or f"avatar_{sid:02d}.mp4")
        reasons = qc_scene(src_file, scene, words, drift)
        if reasons:
            ctx.log.warning("avatar_qc_retry", extra={"job_id": job.id, "scene": sid, "reasons": reasons})
            reasons = qc_scene(src_file, scene, words, drift)
        dest_name = f"avatar_{sid:02d}.mp4"
        if reasons:
            ctx.log.error("avatar_fallback_none", extra={"job_id": job.id, "scene": sid, "reasons": reasons})
            scenes_out.append({"id": sid, "role": scene.get("role"), "source": "none", "fallback": reasons})
            continue
        dest = clips / dest_name
        shutil.copy2(src_file, dest)
        scenes_out.append({"id": sid, "role": scene.get("role"), "file": dest_name, "source": "lipsync_remote", "duration": scene["duration"]})
    adapter = "none" if scenes_out and all(s["source"] == "none" for s in scenes_out) else "lipsync_remote"
    write_meta(job, {
        "adapter": adapter,
        "ai_generated": True,
        "consent_hash": (data.get("consent_hash") or job.params.get("consent_hash")),
        "profile": job.params.get("profile"),
        "scenes": scenes_out,
        "disclosure": "AI-generated",
    })
    return {"meta": "clips/avatar_meta.json"}
