from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from studio.config import Config
from studio.jobs import Job
from studio.qa.approve import video_hash
from studio.qa.limits import load_yaml

Check = dict[str, Any]


def run_checks(job: Job, cfg: Config, limits: dict[str, Any]) -> list[Check]:
    quality = _quality(job)
    spec = _ffprobe(job.dir / "final.mp4")
    checks = [
        _spec(spec, job, limits, quality),
        _audio(job.dir / "final.mp4", limits),
        _captions(job, limits),
        _frames(job, spec, limits),
        _pacing(job, spec, limits),
        _speech(job, limits),
        *_compliance(job, cfg, limits),
        _caption_file(job, cfg, limits),
    ]
    return checks


def transcribe(path: Path, limits: dict[str, Any]) -> str:
    whisper = limits.get("whisper") or {}
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return ""
    _av_open()
    try:
        model = WhisperModel(str(whisper.get("model", "base")), device=str(whisper.get("device", "cpu")), compute_type=str(whisper.get("compute_type", "int8")))
        segments, _info = model.transcribe(str(path), language="en")
        return " ".join(seg.text.strip() for seg in segments).strip()
    except Exception:
        return ""


def _av_open() -> None:
    """PyAV 19 dropped metadata_errors. faster-whisper still passes it."""
    import av

    if getattr(av.open, "_studio_av", False):
        return
    original = av.open

    def open_compat(*args: object, **kwargs: object) -> object:
        kwargs.pop("metadata_errors", None)
        return original(*args, **kwargs)

    open_compat._studio_av = True  # type: ignore[attr-defined]
    av.open = open_compat  # type: ignore[assignment]


def wer(reference: str, hypothesis: str) -> float:
    ref = reference.lower().split()
    hyp = hypothesis.lower().split()
    if not ref:
        return 0.0 if not hyp else 1.0
    prev = list(range(len(hyp) + 1))
    for i, rw in enumerate(ref, 1):
        cur = [i]
        for j, hw in enumerate(hyp, 1):
            cur.append(min(prev[j] + 1, cur[-1] + 1, prev[j - 1] + (rw != hw)))
        prev = cur
    return prev[-1] / len(ref)


def _check(family: str, ok: bool, measured: Any, threshold: Any, fix: str | None, reason: str = "") -> Check:
    return {
        "id": family,
        "family": "compliance" if family in {"consent", "music", "disclosure", "blocked", "claims"} else family,
        "pass": ok,
        "measured": measured,
        "threshold": threshold,
        "fix_stage": fix,
        "reason": reason,
    }


def _spec(spec: dict[str, Any], job: Job, limits: dict[str, Any], quality: str) -> Check:
    target = (limits.get("resolution") or {}).get(quality) or {}
    size = (job.dir / "final.mp4").stat().st_size if (job.dir / "final.mp4").is_file() else 0
    measured = {**spec, "mb": round(size / (1024 * 1024), 2), "quality": quality}
    threshold = {
        "min_s": limits["duration"]["min_s"],
        "max_s": limits["duration"]["max_s"],
        "width": target.get("width"),
        "height": target.get("height"),
        "fps": limits["fps"],
        "codec": limits["codec"],
        "max_mb": limits["max_mb"],
    }
    dur = float(spec.get("duration") or 0)
    fps = float(spec.get("fps") or 0)
    ok = (
        threshold["min_s"] <= dur <= threshold["max_s"]
        and spec.get("width") == threshold["width"]
        and spec.get("height") == threshold["height"]
        and abs(fps - float(threshold["fps"])) <= float(limits["fps_tolerance"])
        and spec.get("codec") == threshold["codec"]
        and measured["mb"] <= float(threshold["max_mb"])
    )
    return _check("spec", ok, measured, threshold, limits["fix_map"]["spec"], "" if ok else "spec")


def _audio(path: Path, limits: dict[str, Any]) -> Check:
    loud, peak, silence, clip = _audio_stats(path, float(limits["max_silence_s"]))
    measured = {"lufs": loud, "true_peak": peak, "max_silence_s": silence, "clip_db": clip}
    threshold = {
        "lufs": limits["loudness_lufs"],
        "tolerance": limits["loudness_tolerance_lu"],
        "true_peak_dbtp": limits["true_peak_dbtp"],
        "max_silence_s": limits["max_silence_s"],
        "clip_db": limits["clip_db"],
    }
    ok = (
        loud is not None
        and abs(loud - float(limits["loudness_lufs"])) <= float(limits["loudness_tolerance_lu"])
        and peak is not None
        and peak < float(limits["true_peak_dbtp"])
        and silence <= float(limits["max_silence_s"])
        and (clip is None or clip < float(limits["clip_db"]))
    )
    return _check("audio", ok, measured, threshold, limits["fix_map"]["audio"], "" if ok else "audio")


def _captions(job: Job, limits: dict[str, Any]) -> Check:
    script = _read(job.dir / "script.json")
    reference = " ".join(str(b.get("line") or "") for b in script.get("beats") or [])
    spoken = job.dir / "audio" / "voice.wav"
    hypothesis = transcribe(spoken if spoken.is_file() else job.dir / "final.mp4", limits)
    score = wer(reference, hypothesis)
    ok = hypothesis != "" and score < float(limits["max_wer"])
    return _check("captions", ok, {"wer": round(score, 4), "hypothesis": hypothesis[:180]}, {"max_wer": limits["max_wer"]}, limits["fix_map"]["captions"], "" if ok else "captions")


def _frames(job: Job, spec: dict[str, Any], limits: dict[str, Any]) -> Check:
    samples = _samples(job.dir / "final.mp4")
    black = frozen = similar = False
    if samples:
        black = any(item[0] < float(limits["black_luma"]) for item in samples)
        run = longest = 1
        for a, b in zip(samples, samples[1:]):
            run = run + 1 if _pixel_delta(a[1], b[1]) < float(limits["frozen_delta"]) else 1
            longest = max(longest, run)
        frozen = longest >= float(limits["frozen_run_s"])
        starts = _scene_starts(job, spec)
        if len(starts) >= 2:
            picked = [samples[min(int(t + 0.99), len(samples) - 1)][1] for t in starts]
            similar = any(_pixel_delta(a, b) < float(limits["scene_min_delta"]) for a, b in zip(picked, picked[1:]))
    ok = bool(samples) and not black and not frozen and not similar
    return _check("frames", ok, {"frames": len(samples), "black": black, "frozen": frozen, "similar_scenes": similar}, {"black_luma": limits["black_luma"], "frozen_run_s": limits["frozen_run_s"], "scene_min_delta": limits["scene_min_delta"]}, limits["fix_map"]["frames"], "" if ok else "frames")


def _pacing(job: Job, spec: dict[str, Any], limits: dict[str, Any]) -> Check:
    script = _read(job.dir / "script.json")
    duration = float(spec.get("duration") or 0)
    cursor = 0.0
    hook_ok = False
    long_scene = False
    cta_ok = False
    for beat in script.get("beats") or []:
        dur = float(beat.get("duration") or 0)
        if beat.get("role") == "hook" and cursor < float(limits["hook_before_s"]):
            hook_ok = True
        if dur > float(limits["scene_max_s"]):
            long_scene = True
        if beat.get("role") == "cta" and cursor >= max(0.0, duration - float(limits["cta_last_s"])):
            cta_ok = True
        cursor += dur
    ok = hook_ok and cta_ok and not long_scene
    return _check("pacing", ok, {"hook": hook_ok, "cta": cta_ok, "scene_over_max": long_scene}, {"hook_before_s": limits["hook_before_s"], "scene_max_s": limits["scene_max_s"], "cta_last_s": limits["cta_last_s"]}, limits["fix_map"]["pacing"], "" if ok else "pacing")


def _speech(job: Job, limits: dict[str, Any]) -> Check:
    words = (_read(job.dir / "audio" / "voice_words.json").get("words") or [])
    start = float(words[0].get("start") or 0) if words else 0.0
    limit = float(limits.get("max_speech_start_s", 0.5))
    ok = not words or start <= limit
    fix = (limits.get("fix_map") or {}).get("speech", "voice")
    return _check("speech", ok, {"start": None if not words else round(start, 3)}, {"max_speech_start_s": limit}, None if ok or not words else fix, "" if ok else "speech")


def _compliance(job: Job, cfg: Config, limits: dict[str, Any]) -> list[Check]:
    return [
        _consent(job, cfg),
        _music(job, cfg),
        _footage(job),
        _disclosure(job, cfg),
        _blocked(job, cfg),
        _claims(job, cfg),
    ]


def _consent(job: Job, cfg: Config) -> Check:
    names = []
    for rel, key in (("audio/voice_meta.json", "profile"), ("clips/avatar_meta.json", "profile")):
        meta = _read(job.dir / rel)
        profile = str(meta.get(key) or "")
        if profile and profile not in {"mock", "default", "none"}:
            names.append((profile, str(meta.get("consent_hash") or meta.get("consent_file_hash") or "")))
    bad = []
    for name, digest in names:
        path = cfg.path("consents") / f"{name}.json"
        if not path.is_file():
            bad.append(name)
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        signed = cfg.path("consents") / Path(str(data.get("signed_file") or "")).name
        if not signed.is_file() or video_hash(signed) != digest and _sha(path) != digest:
            bad.append(name)
    ok = not bad
    return _check("consent", ok, {"profiles": [n for n, _ in names], "bad": bad}, {"consent": True}, None, "" if ok else "consent")


def _music(job: Job, cfg: Config) -> Check:
    meta = _read(job.dir / "assemble_meta.json")
    used = [n for n in (meta.get("music"), meta.get("sfx")) if n]
    bad = []
    for name in used:
        if name == meta.get("music") and _job_music_ok(meta):
            continue
        if not _licensed(cfg, name):
            bad.append(name)
    ok = not bad
    return _check("music", ok, {"used": used, "bad": bad}, {"commercial_use": True}, None, "" if ok else "music license")


def _job_music_ok(meta: dict[str, Any]) -> bool:
    lic = meta.get("music_license") or {}
    if not isinstance(lic, dict) or lic.get("commercial_use") is not True or lic.get("noncommercial"):
        return False
    return bool(lic.get("source") and lic.get("license"))


def _footage(job: Job) -> Check:
    from studio.visuals.credits import blocked, load

    bad = blocked(load(job.dir / "clips" / "credits.json"))
    ok = not bad
    return _check("footage", ok, {"bad": [item.get("id") for item in bad]}, {"commercial_use": True}, None, "" if ok else "noncommercial visual")


def _disclosure(job: Job, cfg: Config) -> Check:
    ai = _ai(job)
    caption = (job.dir / "caption.txt").read_text(encoding="utf-8") if (job.dir / "caption.txt").is_file() else ""
    line = str(cfg.brand.get("disclosure") or "AI-generated")
    ok = (not ai) or (line in caption)
    return _check("disclosure", ok, {"ai_generated": ai, "present": line in caption}, {"line": line}, None, "" if ok else "AI disclosure missing")


def _blocked(job: Job, cfg: Config) -> Check:
    names = [str(n).lower() for n in (load_yaml(cfg, "blocked_names.yaml").get("names") or [])]
    blob = _text_blob(job).lower()
    hits = [n for n in names if n and n in blob]
    ok = not hits
    return _check("blocked", ok, {"hits": hits}, {"names": len(names)}, None, "" if ok else "blocked name")


def _claims(job: Job, cfg: Config) -> Check:
    rules = load_yaml(cfg, "claims_rules.yaml")
    blob = _text_blob(job).lower()
    hits = [phrase for phrases in rules.values() if isinstance(phrases, list) for phrase in phrases if str(phrase).lower() in blob]
    ok = not hits
    return _check("claims", ok, {"hits": hits}, {"manual_review": True}, None, "" if ok else "manual review: claims")


def _caption_file(job: Job, cfg: Config, limits: dict[str, Any]) -> Check:
    script = _read(job.dir / "script.json")
    text = (job.dir / "caption.txt").read_text(encoding="utf-8") if (job.dir / "caption.txt").is_file() else ""
    lines = [ln for ln in text.splitlines() if ln.strip()]
    hook = script["hook"]["text"] if isinstance(script.get("hook"), dict) else str(script.get("hook") or "")
    tags = [t for t in (script.get("hashtags") or [])]
    banned = {str(t).lower() for t in (load_yaml(cfg, "banned_hashtags.yaml").get("tags") or [])}
    used = {t.lower() for t in tags}
    ok = bool(lines) and lines[0] == hook and len(tags) <= int(limits["max_hashtags"]) and len(text) <= int(limits["caption_max_chars"]) and not (used & banned)
    return _check("caption_text", ok, {"first": lines[0] if lines else "", "chars": len(text), "hashtags": len(tags)}, {"max_chars": limits["caption_max_chars"], "max_hashtags": limits["max_hashtags"]}, limits["fix_map"]["caption_text"], "" if ok else "caption.txt")


def _ffprobe(path: Path) -> dict[str, Any]:
    if not path.is_file() or not shutil.which("ffprobe"):
        return {"duration": 0, "width": 0, "height": 0, "fps": 0, "codec": ""}
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,codec_name,width,height,avg_frame_rate", "-of", "json", str(path)],
        check=False, capture_output=True, text=True,
    )
    data = json.loads(out.stdout or "{}")
    video = next((s for s in data.get("streams") or [] if s.get("codec_type") == "video"), {})
    rate = str(video.get("avg_frame_rate") or "0/1")
    num, den = rate.split("/")
    fps = float(num) / float(den) if float(den) else 0.0
    return {
        "duration": float((data.get("format") or {}).get("duration") or 0),
        "width": video.get("width") or 0,
        "height": video.get("height") or 0,
        "fps": round(fps, 3),
        "codec": video.get("codec_name") or "",
    }


def _audio_stats(path: Path, min_silence: float) -> tuple[float | None, float | None, float, float | None]:
    if not path.is_file() or not shutil.which("ffmpeg"):
        return None, None, 999.0, None
    proc = subprocess.run(
        ["ffmpeg", "-i", str(path), "-af", f"loudnorm=print_format=json,silencedetect=n=-40dB:d={min_silence}", "-f", "null", "-"],
        check=False, capture_output=True, text=True,
    )
    err = proc.stderr or ""
    loud = peak = None
    start = err.rfind("{")
    end = err.rfind("}")
    if start >= 0 and end > start:
        try:
            blob = json.loads(err[start : end + 1])
            loud = float(blob.get("input_i"))
            peak = float(blob.get("input_tp"))
        except (TypeError, ValueError, json.JSONDecodeError):
            loud = peak = None
    silence = 0.0
    for line in err.splitlines():
        if "silence_duration:" in line:
            try:
                silence = max(silence, float(line.split("silence_duration:")[-1].strip()))
            except ValueError:
                pass
    clip = None
    stats = subprocess.run(["ffmpeg", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"], check=False, capture_output=True, text=True)
    for line in (stats.stderr or "").splitlines():
        if "max_volume:" in line and "-inf" not in line:
            try:
                clip = float(line.split("max_volume:")[-1].replace("dB", "").strip())
            except ValueError:
                pass
    return loud, peak, silence, clip


def _samples(path: Path) -> list[tuple[float, bytes]]:
    if not path.is_file() or not shutil.which("ffmpeg"):
        return []
    proc = subprocess.run(
        ["ffmpeg", "-i", str(path), "-vf", "fps=1,scale=16:16", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        check=False, capture_output=True,
    )
    raw = proc.stdout
    frame = 16 * 16 * 3
    if len(raw) < frame:
        return []
    out = []
    for i in range(0, len(raw) - frame + 1, frame):
        chunk = raw[i : i + frame]
        out.append((sum(chunk) / frame, chunk))
    return out


def _pixel_delta(a: bytes, b: bytes) -> float:
    if len(a) != len(b) or not a:
        return 255.0
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def _scene_starts(job: Job, spec: dict[str, Any]) -> list[float]:
    script = _read(job.dir / "script.json")
    cursor = 0.0
    starts = []
    for beat in script.get("beats") or []:
        starts.append(cursor)
        cursor += float(beat.get("duration") or 0)
    return starts


def _quality(job: Job) -> str:
    meta = _read(job.dir / "assemble_meta.json")
    return str(meta.get("quality") or job.quality or "draft")


def _read(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _text_blob(job: Job) -> str:
    script = _read(job.dir / "script.json")
    caption = (job.dir / "caption.txt").read_text(encoding="utf-8") if (job.dir / "caption.txt").is_file() else ""
    tags = " ".join(str(t) for t in script.get("hashtags") or [])
    lines = " ".join(str(b.get("line") or "") for b in script.get("beats") or [])
    return f"{script} {lines} {caption} {tags}"


def _ai(job: Job) -> bool:
    for rel in ("audio/voice_meta.json", "clips/avatar_meta.json"):
        if _read(job.dir / rel).get("ai_generated") is True:
            return True
    return False


def _licensed(cfg: Config, name: str) -> bool:
    for kind in ("music", "sfx"):
        for root in (cfg.home / "assets" / kind, cfg.root / "assets" / kind):
            media = root / name
            if not media.is_file():
                continue
            for lic in (media.with_suffix(".license.json"), media.with_name(media.name + ".license.json")):
                if not lic.is_file():
                    continue
                data = json.loads(lic.read_text(encoding="utf-8"))
                return bool(data.get("source") and data.get("license") and data.get("commercial_use") is True)
    return False


def _sha(path: Path) -> str:
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()
