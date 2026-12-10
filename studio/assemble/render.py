from __future__ import annotations

import hashlib
import json
import logging
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from studio.assemble.ass import build_ass, font_file, scenes, write_caption_txt
from studio.lang import HINDI_CAPTION_FONT, is_hindi
from studio.assemble.tailor import write_platforms
from studio.visuals.motion import contrast_ratio, mix_levels
from studio.assemble.bed import mix_filters, mood_of, write_ambience, write_bed
from studio.assemble.soundscape import pick_bed, plan_cues, write_soundscape
from adapters.clipwing_sfx import prepare_ui_cues
from adapters.earshot_sfx import prepare_cue_samples
from studio.assemble.licenses import licensed
from studio.ffmpeg import ffmpeg_bin, run
from studio.voice.wavutil import duration_s, line_gaps
from studio.jobs import Job
from studio.pipeline import FatalStageError, RunContext

log = logging.getLogger("studio.assemble")
MAX_BYTES = 90 * 1024 * 1024
PARALLEL_ENCODES = 4  # independent ffmpeg calls (clip preps, exports) run side by side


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
    digest = _with_settings(digest, ctx)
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
    prepped = [work / f"{int(beat.get('id', 0)):02d}.mp4" for beat in beats]
    with ThreadPoolExecutor(max_workers=PARALLEL_ENCODES) as pool:  # independent ffmpeg calls: run side by side
        list(pool.map(lambda job_args: _prep(*job_args), [
            (src, dest, seconds, width, height, fps, beat.get("role") == "hook", int(beat.get("zoom_dir") or 0))
            for beat, src, seconds, dest in zip(beats, clips, spoken, prepped, strict=True)
        ]))
    video = work / "video.mp4"
    if _beat_audio(job, beats):
        duration = _concat(prepped, video, fps)
        raw = job.dir / "audio" / "voice_raw.wav"
        if raw.is_file():
            voice = raw
    else:
        duration = _join(prepped, spoken, video, fade, fps)
    video = _fx3d(ctx, script, video, spoken, width, height, fps, work)
    if script.get("series") in (ctx.stage_cfg.options.get("loop_seam_series") or []):
        duration = _loop_end(words_path, duration)  # end right after the last word: the replay starts without a gap
    music_path = music[0] if music else None
    music_license = None
    ambience_path = None
    soundscape = None
    if script.get("series") in (ctx.stage_cfg.options.get("soundscape_series") or []):
        # Topic-matched sound design instead of a generic music bed and wind/birds air.
        lines = [str(b.get("line") or "") for b in beats]
        ambience_path = job.dir / "audio" / "soundscape.wav"
        gaps = line_gaps(job.dir / "audio", len(lines) - 1)
        leads = [0.0, *gaps[: len(lines) - 1]]
        bed = (ctx.stage_cfg.options.get("soundscape_beds") or {}).get(script.get("series")) or pick_bed([str(script.get("topic") or ""), *lines])
        cues = plan_cues(lines, spoken, leads, [b.get("sfx") for b in beats])
        clipwing_ui_records = []
        music_path = None
        track = _bgm_track(ctx, script)
        if track is not None:
            music_path, music_license, cues = _beat_bgm(track, job.dir / "audio" / "bgm.wav", spoken, duration, cues)
            bed = "hits"  # the drama drone's own drum pulse would fight the BGM's beat
        sfx_provider = script.get("sfx_provider") or (ctx.stage_cfg.options.get("soundscape_sfx_provider") or {}).get(script.get("series"))
        samples = _samples_dir(ctx, script)
        if sfx_provider == "earshot":
            samples = prepare_cue_samples(
                cues,
                job.dir / "audio" / "earshot_sfx",
                timeout_s=max(1.0, min(180.0, float(ctx.remaining_s()))),
            )
        elif sfx_provider == "clipwing_ui":
            existing_samples = samples
            samples, ui_cues, clipwing_ui_records = prepare_ui_cues(
                script.get("clipwing_ui_cues"),
                job.dir / "audio" / "clipwing_ui_sfx",
                duration_s=duration,
            )
            if existing_samples and existing_samples.is_dir():
                keep = {kind for kind, _start, _length in cues} | {"hook"}
                for kind in keep:
                    for suffix in (".mp3", ".license.json"):
                        source = existing_samples / f"{kind}{suffix}"
                        target = samples / source.name
                        if source.is_file() and not target.exists():
                            shutil.copyfile(source, target)
            cues.extend(ui_cues)
        elif sfx_provider not in (None, "licensed", "procedural"):
            raise ValueError(f"unknown soundscape SFX provider: {sfx_provider}")
        soundscape = write_soundscape(ambience_path, duration, bed, cues, samples)
        if sfx_provider in ("earshot", "clipwing_ui"):
            soundscape["effect_provider"] = sfx_provider
        if clipwing_ui_records:
            soundscape["clipwing_ui_cues"] = clipwing_ui_records
    else:
        if music_path is None:
            chosen = _series_music(ctx, script, duration, job.dir / "audio" / "music.wav")
            if chosen is not None:
                music_path, music_license = chosen  # a real licensed track beats the generated bed
            else:
                music_path = job.dir / "audio" / "music.wav"
                music_license = write_bed(music_path, duration, mood)
        if (ctx.stage_cfg.options.get("ambience") or ["wind", "birds"]):
            ambience_path = job.dir / "audio" / "ambience.wav"
            write_ambience(ambience_path, duration, _cue_windows(beats, spoken) or None)
    words = json.loads(words_path.read_text(encoding="utf-8")).get("words") or []
    font_name, _font_path = font_file(ctx.cfg.root, ctx.cfg.brand)
    if any(is_hindi(str(w.get("word") or "")) for w in words):
        font_name = HINDI_CAPTION_FONT  # the brand font has no Devanagari glyphs
    brand = _caption_brand(ctx, job.series)
    ass = work / "captions.ass"
    ass.write_text(build_ass(words, width, height, brand, font_name, _punches(beats, spoken)), encoding="utf-8")
    final = job.dir / "final.mp4"
    levels = mix_levels(ctx.stage_cfg.options)
    series_db = (ctx.stage_cfg.options.get("soundscape_db_series") or {}).get(script.get("series"))
    if soundscape is not None and series_db is not None:
        levels = {**levels, "soundscape_db": float(series_db)}  # drama score sits higher than an explainer bed
    final_db = (ctx.stage_cfg.options.get("final_lufs_series") or {}).get(script.get("series"))
    if final_db is not None:
        levels = {**levels, "final_lufs": float(final_db)}  # the generated bansuri bed lands 1.5 LU under target at -14
    block = (ctx.cfg.pipeline.get("render") or {}).get(quality) or {}
    encode_crf = int(block.get("crf", 18 if quality == "final" else 23))
    encode_preset = str(block.get("preset", "fast"))
    note = _credits_note(job)
    sfx_layers = _prepare_semantic_sfx(ctx, beats, spoken, fade, whoosh_on)
    duck = _mux(video, voice, music_path, sfx[0] if sfx else None, ass, final, duration, width, height, fps, quality, ambience_path, crf=encode_crf, preset=encode_preset, levels=levels, comment=note, grain=grain, sfx_layers=sfx_layers, soundscape=soundscape is not None)
    if final.stat().st_size > MAX_BYTES:
        duck = _mux(video, voice, music_path, sfx[0] if sfx else None, ass, final, duration, width, height, fps, quality, ambience_path, crf=32, preset="veryfast", levels=levels, comment=note, grain=grain, sfx_layers=sfx_layers, soundscape=soundscape is not None)
    ai = _ai(job)
    (job.dir / "caption.txt").write_text(write_caption_txt(script, ctx.cfg.brand, ai), encoding="utf-8")
    _cover(final, job.dir / "cover.jpg", str(script.get("cover_text") or ""), ctx.cfg.brand, ctx.cfg.root, width, height)
    meta = {
        "quality": quality,
        "width": width,
        "height": height,
        "fps": fps,
        "hash": digest,
        "music": music_path.name if music_path else None,
        "soundscape": soundscape,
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
    kinds = [str(kind) for kind in (ctx.stage_cfg.options.get("exports") or [])]
    with ThreadPoolExecutor(max_workers=2) as pool:  # extra aspect ratios and platform cuts only read final.mp4
        exported = pool.submit(_exports, final, job.dir, kinds, width, height)
        platforms = pool.submit(write_platforms, final, job.dir, ctx.cfg.brand, ctx.cfg.root, script, width, height)
        exported.result()
        meta["distribution"] = platforms.result()
    meta["exports"] = list(ctx.stage_cfg.options.get("exports") or [])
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
    def one(kind: str) -> None:
        dest = folder / f"final-{kind}.mp4"
        if dest.is_file() and dest.stat().st_size > 0 and dest.stat().st_mtime >= final.stat().st_mtime:
            return
        tw, th = export_wh(kind, width, height)
        vf = f"scale={tw}:{th}:force_original_aspect_ratio=increase,crop={tw}:{th},fps=30,format=yuv420p"
        run(["-i", str(final), "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(dest)])

    with ThreadPoolExecutor(max_workers=PARALLEL_ENCODES) as pool:
        list(pool.map(one, [kind for kind in kinds if kind in {"square", "wide"}]))


def _caption_brand(ctx: RunContext, series: str | None = None) -> dict[str, Any]:
    """Brand captions, then the series' own caption look, then explicit stage options (which win)."""
    brand = dict(ctx.cfg.brand)
    own = (ctx.cfg.series.get("series") or {}).get(series or "") or {}
    captions = dict(brand.get("captions") or {})
    captions.update(own.get("captions") or {})
    captions.update(ctx.stage_cfg.options.get("captions") or {})
    brand["captions"] = captions
    if own.get("caption_box"):
        brand["caption_box"] = dict(own["caption_box"])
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


_RENDER_CODE = sorted(Path(__file__).parent.glob("*.py"))


def _with_settings(digest: str, ctx: Any) -> str:
    """The cache key also covers how we render: brand/caption settings, stage options and the
    assemble code itself, so a style or mixing change never reuses a stale video."""
    h = hashlib.sha256(digest.encode())
    h.update(json.dumps([ctx.cfg.brand, ctx.stage_cfg.options], sort_keys=True, default=str).encode())
    for path in _RENDER_CODE:
        h.update(path.read_bytes())
    return h.hexdigest()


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
    from studio.voice.wavutil import line_gaps

    gaps = [*line_gaps(job.dir / "audio", max(0, len(beats) - 1)), 0.0]  # nothing after the last line
    durs = []
    for i, beat in enumerate(beats):
        wav = job.dir / "audio" / "beats" / f"{int(beat.get('id', i)):02d}.wav"
        if wav.is_file():
            durs.append(max(0.8, duration_s(wav) + gaps[i]))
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


def _punches(beats: list[dict[str, Any]], spoken: list[float] | None = None) -> list[dict[str, Any]]:
    """Big punch words, timed from the real spoken scene starts when known; never over a diagram."""
    found = []
    starts = [sum(spoken[:i]) for i in range(len(spoken))] if spoken and len(spoken) == len(beats) else None
    for i, beat in enumerate(beats):
        punch = beat.get("punch") if beat.get("shot_type") == "text-punch" else None
        if not isinstance(punch, dict) or not punch.get("text") or beat.get("diagram"):
            continue
        begin = starts[i] if starts else float(beat.get("start") or 0)
        end = begin + spoken[i] if starts and spoken else float(beat.get("end") or begin + 1.1)
        start = begin + float(punch.get("at") or 0)
        found.append({"start": start, "end": min(end, start + 1.1), "text": str(punch["text"])})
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


LOOP_TAIL_S = 0.15  # VIRAL_SHORTS_BIBLE loop seam: under 0.15 s of silence after the final word


def _loop_end(words_path: Path, duration: float) -> float:
    words = json.loads(words_path.read_text(encoding="utf-8")).get("words") or []
    if not words:
        return duration
    return round(min(duration, float(words[-1]["end"]) + LOOP_TAIL_S), 3)


def _fx3d(ctx: RunContext, script: dict[str, Any], video: Path, spoken: list[float], width: int, height: int, fps: int, work: Path) -> Path:
    """Lay the series' 3D overlays (fx3d: Three.js + Rapier + bloom) on their scenes, if any."""
    spec = (ctx.stage_cfg.options.get("fx3d_series") or {}).get(script.get("series"))
    if not spec:
        return video
    from studio.visuals.fx3d import cached_frames, composite, plan

    starts = [sum(spoken[:i]) for i in range(len(spoken))]
    layers = []
    for scene, effect, text, start, seconds in plan(spec, starts, spoken):
        try:
            layers.append((cached_frames(ctx.cfg.root, effect, seconds, width, height, fps, text=text, seed=7 + scene), start))
        except (OSError, RuntimeError, ValueError) as exc:  # a missing bundle or browser skips the layer, not the reel
            log.warning("fx3d_skip", extra={"scene": scene, "effect": effect, "reason": str(exc)[:200]})
    if not layers:
        return video
    dest = work / "video_fx.mp4"
    composite(video, layers, dest, fps)
    return dest


def _bgm_track(ctx: RunContext, script: dict[str, Any]) -> Path | None:
    """Licensed BGM for this series (assemble option bgm_series), if any."""
    rel = (ctx.stage_cfg.options.get("bgm_series") or {}).get(script.get("series"))
    path = (Path(ctx.cfg.root) / str(rel)) if rel else None
    return path if path is not None and path.is_file() else None


def _series_music(ctx: RunContext, script: dict[str, Any], duration: float = 0.0, dest: Path | None = None) -> tuple[Path, dict[str, Any]] | None:
    """Background bed for this series (assemble option music_series): "bansuri" is generated, anything else is a licensed file."""
    from studio.assemble.beatsync import licence

    rel = (ctx.stage_cfg.options.get("music_series") or {}).get(script.get("series"))
    if not rel:
        return None
    if str(rel) == "bansuri":
        from studio.assemble.bansuri import write_bansuri_bed

        target = dest or Path(ctx.cfg.root) / "bansuri.wav"
        return target, write_bansuri_bed(target, duration)
    path = Path(ctx.cfg.root) / str(rel)
    if not path.is_file():
        return None
    return path, {**licence(path), "file": path.name}


def _beat_bgm(track: Path, dest: Path, spoken: list[float], duration: float, cues: list[tuple[str, float, float]]) -> tuple[Path, dict[str, Any], list[tuple[str, float, float]]]:
    """Cut the BGM where most scene cuts land on its beats (librosa) and snap the hits to the beat."""
    from studio.assemble.beatsync import analyze, best_offset, licence, snap_cues, write_bgm

    record = licence(track)
    grid = analyze(track)
    cuts, t = [], 0.0
    for seconds in spoken:  # scene lengths already hold the gap after each line
        t += seconds
        cuts.append(round(t, 3))
    offset = best_offset(grid["beats"], cuts[:-1], duration, float(grid["duration"]))
    write_bgm(track, dest, offset, duration)
    record = {**record, "file": track.name, "offset_s": offset, "tempo": grid["tempo"]}
    log.info("bgm_beat_sync", extra={"track": track.name, "offset": offset, "tempo": grid["tempo"]})
    return dest, record, snap_cues(cues, grid["beats"], offset)


def _samples_dir(ctx: RunContext, script: dict[str, Any]) -> Path | None:
    """Folder of licensed recorded SFX for this series (assemble option soundscape_samples), if any."""
    rel = (ctx.stage_cfg.options.get("soundscape_samples") or {}).get(script.get("series"))
    return (Path(ctx.cfg.root) / str(rel)) if rel else None


def _mux(video: Path, voice: Path, music: Path | None, sfx: Path | None, ass: Path, dest: Path, duration: float, w: int, h: int, fps: int, quality: str, ambience: Path | None = None, crf: int | None = None, preset: str | None = None, levels: dict[str, Any] | None = None, comment: str = "", grain: str = "", sfx_layers: list[tuple[Path, list[float], float]] | None = None, soundscape: bool = False) -> str:
    levels = levels or {}
    narration = float(levels.get("narration_lufs", -14))
    music_db = float(levels.get("music_db", -22))
    effects_db = float(levels.get("effects_db", -28))
    sfx_layers = sfx_layers or []
    if crf is None:
        crf = 18 if quality == "final" else 23
    preset = preset or "fast"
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
            ambience_af=f"volume={float(levels.get('soundscape_db', -14)):.1f}dB" if soundscape else None,
            final_lufs=float(levels.get("final_lufs", -14.0)),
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
