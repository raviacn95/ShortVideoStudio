from __future__ import annotations

import hashlib
import json
import logging
import shutil
import subprocess
from pathlib import Path
from typing import Any

from studio.assemble.ass import build_ass, font_file, scenes, write_caption_txt
from studio.assemble.tailor import write_platforms
from studio.visuals.motion import contrast_ratio, mix_levels
from studio.assemble.bed import mix_filters, mood_of, write_ambience, write_bed
from studio.assemble.licenses import licensed
from studio.ffmpeg import ffmpeg_bin, run
from studio.voice.wavutil import duration_s
from studio.jobs import Job
from studio.pipeline import FatalStageError, RunContext

log = logging.getLogger("studio.assemble")
MAX_BYTES = 90 * 1024 * 1024


def assemble(job: Job, ctx: RunContext) -> dict[str, str]:
    script_path = job.dir / "script.json"
    voice = job.dir / "audio" / "voice.wav"
    words_path = job.dir / "audio" / "voice_words.json"
    if not script_path.is_file() or not voice.is_file() or not words_path.is_file():
        raise FatalStageError("assemble: need script.json, audio/voice.wav, audio/voice_words.json")
    script = json.loads(script_path.read_text(encoding="utf-8"))
    beats = scenes(script)
    if not beats:
        raise FatalStageError("assemble: script has no beats")
    clips = []
    for beat in beats:
        path = job.dir / "clips" / f"{int(beat.get('id', 0)):02d}.mp4"
        if not path.is_file():
            raise FatalStageError(f"assemble: missing clip {path.name}")
        clips.append(path)
    music = licensed(ctx.cfg, "music")
    sfx = licensed(ctx.cfg, "sfx")
    quality, width, height, fps = _size(ctx)
    mood = mood_of(script)
    grain = grain_vf(quality, _grain_amount(ctx), _grain_on(ctx))
    whoosh_on = whoosh_enabled(quality, ctx.stage_cfg.options.get("whoosh"), _learner_whoosh())
    digest = _hash(job, beats, clips, voice, words_path, quality, width, height, mood, grain, whoosh_on)
    cache = ctx.cfg.home / "data" / "assemble_cache" / digest
    if all((cache / name).is_file() for name in _outputs(ctx)):
        _copy_cache(cache, job, ctx)
        ctx.log.info("assemble_cache_hit", extra={"job_id": job.id, "hash": digest})
        return _artifacts()
    work = job.dir / "assemble"
    if work.exists():
        shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    fade = float(((ctx.cfg.brand.get("look") or {}).get("transition_s")) or 0.15)
    spoken = _spoken_durations(job, beats)
    prepped = []
    for beat, src, seconds in zip(beats, clips, spoken, strict=True):
        dest = work / f"{int(beat.get('id', 0)):02d}.mp4"
        _prep(src, dest, seconds, width, height, fps, beat.get("role") == "hook", int(beat.get("zoom_dir") or 0))
        prepped.append(dest)
    video = work / "video.mp4"
    if _beat_audio(job, beats):
        duration = _concat(prepped, video, fps)
        raw = job.dir / "audio" / "voice_raw.wav"
        if raw.is_file():
            voice = raw
    else:
        duration = _join(prepped, spoken, video, fade, fps)
    music_path = music[0] if music else None
    music_license = None
    if music_path is None:
        music_path = job.dir / "audio" / "music.wav"
        music_license = write_bed(music_path, duration, mood)
    ambience_path = None
    if (ctx.stage_cfg.options.get("ambience") or ["wind", "birds"]):
        ambience_path = job.dir / "audio" / "ambience.wav"
        write_ambience(ambience_path, duration, _cue_windows(beats, spoken) or None)
    words = json.loads(words_path.read_text(encoding="utf-8")).get("words") or []
    font_name, _font_path = font_file(ctx.cfg.root, ctx.cfg.brand)
    brand = _caption_brand(ctx)
    ass = work / "captions.ass"
    ass.write_text(build_ass(words, width, height, brand, font_name, _punches(beats)), encoding="utf-8")
    final = job.dir / "final.mp4"
    levels = mix_levels(ctx.stage_cfg.options)
    block = (ctx.cfg.pipeline.get("render") or {}).get(quality) or {}
    encode_crf = int(block.get("crf", 18 if quality == "final" else 23))
    encode_preset = str(block.get("preset", "slow" if quality == "final" else "fast"))
    note = _credits_note(job)
    sfx_layers = _prepare_semantic_sfx(ctx, beats, spoken, fade, whoosh_on)
    duck = _mux(video, voice, music_path, sfx[0] if sfx else None, ass, final, duration, width, height, fps, quality, ambience_path, crf=encode_crf, preset=encode_preset, levels=levels, comment=note, grain=grain, sfx_layers=sfx_layers)
    if final.stat().st_size > MAX_BYTES:
        duck = _mux(video, voice, music_path, sfx[0] if sfx else None, ass, final, duration, width, height, fps, quality, ambience_path, crf=32, preset="veryfast", levels=levels, comment=note, grain=grain, sfx_layers=sfx_layers)
    ai = _ai(job)
    (job.dir / "caption.txt").write_text(write_caption_txt(script, ctx.cfg.brand, ai), encoding="utf-8")
    _cover(final, job.dir / "cover.jpg", str(script.get("cover_text") or ""), ctx.cfg.brand, ctx.cfg.root, width, height)
    meta = {
        "quality": quality,
        "width": width,
        "height": height,
        "fps": fps,
        "hash": digest,
        "music": music_path.name,
        "music_license": music_license,
        "sfx": sfx[0].name if sfx else None,
        "ai_generated": ai,
        "cached": False,
        "duration_s": round(duration, 3),
        "mix": levels,
        "caption_contrast": round(_contrast(brand), 2),
        "duck": duck,
        "grain": bool(grain),
        "whoosh": bool(sfx_layers),
        "sfx_cues": sum(len(c) for _, c, _ in sfx_layers),
    }
    teaser_s = float(ctx.stage_cfg.options.get("teaser_s") or 0)
    if teaser_s > 0:
        run(["-i", str(final), "-t", f"{teaser_s:.1f}", "-c", "copy", str(job.dir / "teaser.mp4")])
        meta["teaser_s"] = teaser_s
    _exports(final, job.dir, [str(kind) for kind in (ctx.stage_cfg.options.get("exports") or [])], width, height)
    meta["exports"] = list(ctx.stage_cfg.options.get("exports") or [])
    meta["distribution"] = write_platforms(final, job.dir, ctx.cfg.brand, ctx.cfg.root, script, width, height)
    (job.dir / "assemble_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    cache.mkdir(parents=True, exist_ok=True)
    for name in _outputs(ctx):
        src = job.dir / name
        shutil.copy2(src, cache / name)
    ctx.log.info("assemble_done", extra={"job_id": job.id, "quality": quality, "music": meta["music"]})
    return _artifacts()


def _outputs(ctx: RunContext) -> tuple[str, ...]:
    names = ["final.mp4", "cover.jpg", "caption.txt", "assemble_meta.json"]
    if float((ctx.stage_cfg.options.get("teaser_s") or 0)) > 0:
        names.append("teaser.mp4")
    for kind in ctx.stage_cfg.options.get("exports") or []:
        names.append(f"final-{kind}.mp4")
    names.extend(["final-youtube.mp4", "final-instagram.mp4", "distribution.json", "thumbnail.jpg"])
    return tuple(names)


def export_wh(kind: str, width: int, height: int) -> tuple[int, int]:
    if kind == "square":
        side = min(width, height)
        return side, side
    if kind == "wide":
        return (height, width) if height > width else (width, height)
    return width, height


def _exports(final: Path, folder: Path, kinds: list[str], width: int, height: int) -> None:
    for kind in kinds:
        if kind not in {"square", "wide"}:
            continue
        dest = folder / f"final-{kind}.mp4"
        if dest.is_file() and dest.stat().st_size > 0 and dest.stat().st_mtime >= final.stat().st_mtime:
            continue
        tw, th = export_wh(kind, width, height)
        vf = f"scale={tw}:{th}:force_original_aspect_ratio=increase,crop={tw}:{th},fps=30,format=yuv420p"
        run(["-i", str(final), "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(dest)])


def _caption_brand(ctx: RunContext) -> dict[str, Any]:
    brand = dict(ctx.cfg.brand)
    captions = dict(brand.get("captions") or {})
    captions.update(ctx.stage_cfg.options.get("captions") or {})
    brand["captions"] = captions
    return brand


def _contrast(brand: dict[str, Any]) -> float:
    captions = brand.get("captions") or {}
    return contrast_ratio(str(captions.get("color", "#FFFFFF")), str(captions.get("stroke", "#0F0F14")))


def _cue_windows(beats: list[dict[str, Any]], durations: list[float]) -> list[tuple[float, float, list[str]]]:
    windows: list[tuple[float, float, list[str]]] = []
    start = 0.0
    for beat, dur in zip(beats, durations, strict=True):
        cues = [str(cue) for cue in (beat.get("cues") or [])]
        if cues:
            windows.append((start, start + dur, cues))
        start += dur
    return windows


def _credits_note(job: Job) -> str:
    path = job.dir / "clips" / "credits.json"
    if not path.is_file():
        return "credits=none"
    rows = json.loads(path.read_text(encoding="utf-8"))
    parts = [f"{row.get('id')}:{row.get('license')}" for row in rows if isinstance(row, dict)]
    return ("credits=" + ",".join(parts))[:240]


def _copy_cache(cache: Path, job: Job, ctx: RunContext) -> None:
    for name in _outputs(ctx):
        shutil.copy2(cache / name, job.dir / name)
    meta_path = job.dir / "assemble_meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["cached"] = True
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")


def _artifacts() -> dict[str, str]:
    return {"final": "final.mp4", "cover": "cover.jpg", "caption": "caption.txt", "meta": "assemble_meta.json"}


def _size(ctx: RunContext) -> tuple[str, int, int, int]:
    quality = "draft" if ctx.dry_run or ctx.quality != "final" else "final"
    block = (ctx.cfg.pipeline.get("render") or {}).get(quality) or {}
    if quality == "final":
        return quality, 1080, 1920, 30
    return quality, int(block.get("width", 540)), int(block.get("height", 960)), int(block.get("fps", 30))


def _hash(job: Job, beats: list[dict[str, Any]], clips: list[Path], voice: Path, words: Path, quality: str, w: int, h: int, mood: str, grain: str, whoosh_on: bool) -> str:
    digest = hashlib.sha256()
    digest.update(f"{quality}:{w}x{h}:{mood}:{grain}:{int(whoosh_on)}".encode())
    digest.update((job.dir / "script.json").read_bytes())
    digest.update(voice.read_bytes())
    digest.update(words.read_bytes())
    for extra in (job.dir / "clips" / "avatar_meta.json", job.dir / "audio" / "voice_meta.json"):
        if extra.is_file():
            digest.update(extra.read_bytes())
    for clip in clips:
        digest.update(clip.read_bytes())
    digest.update(json.dumps(beats, default=str).encode())
    return digest.hexdigest()


def _spoken_durations(job: Job, beats: list[dict[str, Any]]) -> list[float]:
    gap = 0.1
    durs = []
    last = len(beats) - 1
    for i, beat in enumerate(beats):
        wav = job.dir / "audio" / "beats" / f"{int(beat.get('id', i)):02d}.wav"
        if wav.is_file():
            extra = 0.0 if i == last else gap
            durs.append(max(0.8, duration_s(wav) + extra))
        else:
            durs.append(float(beat["duration"]))
    return durs


def _beat_audio(job: Job, beats: list[dict[str, Any]]) -> bool:
    return all((job.dir / "audio" / "beats" / f"{int(beat.get('id', i)):02d}.wav").is_file() for i, beat in enumerate(beats))


def _concat(clips: list[Path], dest: Path, fps: int) -> float:
    args: list[str] = []
    for clip in clips:
        args += ["-i", str(clip)]
    chain = ";".join(f"[{i}:v]setsar=1,format=yuv420p[v{i}]" for i in range(len(clips)))
    refs = "".join(f"[v{i}]" for i in range(len(clips)))
    run([
        *args, "-filter_complex", f"{chain};{refs}concat=n={len(clips)}:v=1:a=0[vout]",
        "-map", "[vout]", "-r", str(fps), "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-an", str(dest),
    ])
    return duration_s_video(dest)


def duration_s_video(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
        check=True, capture_output=True, text=True,
    )
    return float(out.stdout.strip() or "0")


def _punches(beats: list[dict[str, Any]]) -> list[dict[str, Any]]:
    found = []
    for beat in beats:
        punch = beat.get("punch") if beat.get("shot_type") == "text-punch" else None
        if not isinstance(punch, dict) or not punch.get("text"):
            continue
        start = float(beat.get("start") or 0) + float(punch.get("at") or 0)
        found.append({"start": start, "end": min(float(beat.get("end") or start + 1.1), start + 1.1), "text": str(punch["text"])})
    return found


def _prep(src: Path, dest: Path, dur: float, w: int, h: int, fps: int, hook: bool, zoom_dir: int = 0) -> None:
    if zoom_dir:
        frames = max(1, round(dur * fps))
        z = f"1+0.06*on/{frames}" if zoom_dir > 0 else f"1.06-0.06*on/{frames}"
        sw, sh = int(w * 1.3), int(h * 1.3)
        vf = (
            f"fps={fps},scale={sw}:{sh}:force_original_aspect_ratio=increase,crop={sw}:{sh},"
            f"zoompan=z={z}:x=iw/2-(iw/zoom/2):y=ih/2-(ih/zoom/2):d=1:s={w}x{h}:fps={fps},"
            f"eq=contrast=1.06:saturation=1.1,format=yuv420p"
        )
        run(["-stream_loop", "-1", "-i", str(src), "-t", f"{dur:.3f}", "-vf", vf, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(dest)])
        return
    fg = f"scale={int(w * 1.04)}:{int(h * 1.04)}:force_original_aspect_ratio=decrease" if hook else f"scale={w}:{h}:force_original_aspect_ratio=decrease"
    vf = (
        f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},boxblur=20:1[bg];"
        f"[0:v]{fg}[fg];"
        f"[bg][fg]overlay=(W-w)/2:(H-h)/2,fps={fps},eq=contrast=1.04:saturation=1.06,format=yuv420p"
    )
    run(["-stream_loop", "-1", "-i", str(src), "-t", f"{dur:.3f}", "-filter_complex", vf, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(dest)])


def _join(clips: list[Path], durs: list[float], dest: Path, fade: float, fps: int) -> float:
    if len(clips) == 1:
        shutil.copy2(clips[0], dest)
        return durs[0]
    args: list[str] = []
    for clip in clips:
        args += ["-i", str(clip)]
    parts = []
    offset = durs[0] - fade
    last = "[0:v]"
    for i in range(1, len(clips)):
        out = "[vout]" if i == len(clips) - 1 else f"[v{i}]"
        parts.append(f"{last}[{i}:v]xfade=transition=fade:duration={fade:.3f}:offset={max(offset, 0):.3f}{out}")
        last = out
        offset += durs[i] - fade
    run([*args, "-filter_complex", ";".join(parts), "-map", "[vout]", "-r", str(fps), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", str(dest)])
    return max(0.1, sum(durs) - fade * (len(clips) - 1))


def grain_vf(quality: str, amount: float, enabled: bool) -> str:
    if quality != "final" or not enabled or amount <= 0:
        return ""
    strength = max(1, min(6, int(round(amount * 100))))
    return f",noise=alls={strength}:allf=t+u"


def whoosh_enabled(quality: str, option: object, learner_on: bool) -> bool:
    if quality != "final":
        return False
    if option is None:
        return learner_on
    return bool(option)


def duck_or_static(side_args: list[str], static_args: list[str]) -> str:
    try:
        run(side_args)
        return "sidechain"
    except subprocess.CalledProcessError:
        log.warning("duck_fallback", extra={"reason": "sidechaincompress"})
        run(static_args)
        return "static"


def _grain_amount(ctx: RunContext) -> float:
    return float(((ctx.cfg.brand.get("look") or {}).get("grain")) or 0)


def _grain_on(ctx: RunContext) -> bool:
    return bool(ctx.stage_cfg.options.get("grain", True))


def _learner_whoosh() -> bool:
    from studio.learner import guide

    return bool(guide().get("whoosh_on_cut"))


def _prepare_semantic_sfx(
    ctx: RunContext,
    beats: list[dict[str, Any]],
    durations: list[float],
    fade: float,
    enabled: bool,
) -> list[tuple[Path, list[float], float]]:
    if not enabled:
        return []
    from studio.assemble.sfx import ensure_sfx, semantic_cuts

    root = ctx.cfg.root
    sfx_dir = ensure_sfx(root)
    whoosh, riser, boom = semantic_cuts(beats, durations, fade)
    layers: list[tuple[Path, list[float], float]] = []
    base = float((ctx.stage_cfg.options.get("mix") or {}).get("effects_floor_db", -30))
    mapping = (("whoosh.wav", whoosh, 0.0), ("riser.wav", riser, -2.0), ("boom.wav", boom, 4.0))
    for name, cuts, adj in mapping:
        if not cuts:
            continue
        path = sfx_dir / name
        if not path.is_file():
            if name != "whoosh.wav":
                log.warning("sfx_missing", extra={"file": name})
                continue
            from studio.assemble.bed import write_whoosh

            try:
                write_whoosh(path)
            except (subprocess.CalledProcessError, OSError):
                log.warning("sfx_skip", extra={"reason": "synth_failed"})
                continue
        layers.append((path, cuts, base + adj))
    return layers


def _mux(video: Path, voice: Path, music: Path | None, sfx: Path | None, ass: Path, dest: Path, duration: float, w: int, h: int, fps: int, quality: str, ambience: Path | None = None, crf: int | None = None, preset: str | None = None, levels: dict[str, Any] | None = None, comment: str = "", grain: str = "", sfx_layers: list[tuple[Path, list[float], float]] | None = None) -> str:
    levels = levels or {}
    narration = float(levels.get("narration_lufs", -14))
    music_db = float(levels.get("music_db", -22))
    effects_db = float(levels.get("effects_db", -28))
    sfx_layers = sfx_layers or []
    if crf is None:
        crf = 18 if quality == "final" else 23
    preset = preset or ("slow" if quality == "final" else "fast")
    rate = "192k" if quality == "final" else "128k"
    escaped = str(ass).replace("\\", "/").replace(":", r"\:")
    voice_af = "anull" if _silent(voice) else f"equalizer=f=200:width_type=q:width=1:g=1.5,equalizer=f=3200:width_type=q:width=1:g=2,loudnorm=I={narration}:TP=-1.5:LRA=11,alimiter=limit=0.89:level=false,aresample=48000"
    vf = f"ass='{escaped}',scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,fps={fps}{grain},format=yuv420p"

    def args(sidechain: bool) -> list[str]:
        inputs = ["-i", str(video), "-i", str(voice)]
        if music is not None:
            inputs += ["-stream_loop", "-1", "-i", str(music)]
        if sfx is not None:
            inputs += ["-i", str(sfx)]
        if ambience is not None:
            inputs += ["-i", str(ambience)]
        idx = 2 + int(music is not None) + int(sfx is not None) + int(ambience is not None)
        mix_sfx: list[tuple[int, list[float], float, str]] = []
        for i, (path, cuts, db) in enumerate(sfx_layers):
            inputs += ["-i", str(path)]
            mix_sfx.append((idx + i, cuts, db, f"sfx{i}"))
        filters = mix_filters(
            duration,
            voice_af,
            music_db,
            effects_db,
            music=music is not None,
            sfx=sfx is not None,
            ambience=ambience is not None,
            sidechain=sidechain and music is not None,
            sfx_layers=mix_sfx,
        )
        return [
            *inputs, "-filter_complex", ";".join(filters),
            "-map", "0:v", "-map", "[aout]", "-vf", vf,
            "-c:v", "libx264", "-preset", preset, "-pix_fmt", "yuv420p", "-crf", str(crf),
            "-c:a", "aac", "-b:a", rate, "-ar", "48000",
            "-movflags", "+faststart", "-metadata", f"comment={comment}", "-t", f"{duration:.3f}",
            str(dest),
        ]

    if music is not None and levels.get("duck", True):
        return duck_or_static(args(True), args(False))
    run(args(False))
    return "static"


def _silent(path: Path) -> bool:
    try:
        out = subprocess.run(
            [ffmpeg_bin(), "-i", str(path), "-af", "volumedetect", "-f", "null", "-"],
            check=False, capture_output=True, text=True,
        )
    except OSError:
        return False
    text = out.stderr or ""
    if "mean_volume: -inf" in text or "max_volume: -inf" in text:
        return True
    return False


def _ai(job: Job) -> bool:
    for rel in ("clips/avatar_meta.json", "audio/voice_meta.json"):
        path = job.dir / rel
        if path.is_file() and json.loads(path.read_text(encoding="utf-8")).get("ai_generated") is True:
            return True
    return False


def _cover(video: Path, dest: Path, title: str, brand: dict[str, Any], root: Path, w: int, h: int) -> None:
    frame = dest.with_suffix(".frame.png")
    run(["-ss", "0.2", "-i", str(video), "-frames:v", "1", str(frame)])
    from PIL import Image, ImageDraw, ImageFont

    image = Image.open(frame).convert("RGB")
    draw = ImageDraw.Draw(image)
    _name, font_path = font_file(root, brand)
    size = max(24, int(int((brand.get("cover") or {}).get("size", 110)) * h / 1920))
    font = ImageFont.truetype(str(font_path), size) if font_path else ImageFont.load_default()
    box_h = int(w * 5 / 4)
    top = max((h - box_h) // 2, int(150 * h / 1920))
    bottom = min(top + box_h, h - int(150 * h / 1920))
    cy = (top + bottom) // 2
    text = title.strip() or " "
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x = max(int(60 * w / 1080), (w - tw) // 2)
    y = cy - th // 2
    draw.text((x, y), text, font=font, fill="#FFFFFF", stroke_width=max(2, size // 18), stroke_fill="#0F0F14")
    image.save(dest, quality=90)
    frame.unlink(missing_ok=True)
