from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
from pathlib import Path
import subprocess
import wave
import requests
import edge_tts

try:
    from .config import BeatSpec, PipelineConfig
except (ImportError, ValueError):
    from config import BeatSpec, PipelineConfig


def _probe_duration_seconds(audio_path: Path) -> float:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(audio_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return max(0.2, float(res.stdout.strip()))


def _synth_voicestudio(beat: BeatSpec, cfg: PipelineConfig, out_wav: Path) -> Path:
    active_voice = cfg.voicestudio_voice_id
    if active_voice in ("rv", "default"):
        active_voice = "rv_hindi" if cfg.voicestudio_language == "hi" else "rv_english"

    raw = (
        f"vs|{cfg.voicestudio_base_url}|{cfg.voicestudio_model}|{active_voice}|"
        f"{cfg.voicestudio_language}|{cfg.voicestudio_speed}|{cfg.voicestudio_seed}|{beat.instruct}|{beat.narration_hi}"
    )
    key = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
    cache_file = cfg.cache_dir / "tts" / f"{key}.wav"

    if cache_file.exists() and cache_file.stat().st_size > 100:
        out_wav.write_bytes(cache_file.read_bytes())
        return out_wav

    payload: dict = {
        "model": cfg.voicestudio_model,
        "voice": active_voice,
        "input": beat.narration_hi,
        "language": cfg.voicestudio_language,
        "response_format": "wav",
        "speed": cfg.voicestudio_speed,
    }
    if beat.instruct:
        payload["instruct"] = beat.instruct
    if cfg.voicestudio_seed is not None:
        payload["seed"] = cfg.voicestudio_seed

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {cfg.voicestudio_api_key}",
    }
    resp = requests.post(
        f"{cfg.voicestudio_base_url}/audio/speech",
        json=payload,
        headers=headers,
        timeout=15.0,
    )
    resp.raise_for_status()
    if not resp.content or len(resp.content) < 100:
        raise RuntimeError("VoiceStudio returned empty/invalid WAV payload")

    cache_file.write_bytes(resp.content)
    out_wav.write_bytes(resp.content)
    return out_wav


async def _edge_tts_to_mp3(text: str, voice: str, speed: float, out_mp3: Path) -> None:
    pct = int(round((speed - 1.0) * 100))
    rate_str = f"{pct:+d}%"
    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate_str)
    await communicate.save(str(out_mp3))


def _resolve_edge_voice(cfg: PipelineConfig) -> str:
    voice = cfg.edge_tts_voice
    if cfg.voicestudio_language == "en" and ("hi-" in voice or voice == "hi-IN-MadhurNeural"):
        return "en-IN-PrabhatNeural"
    elif cfg.voicestudio_language == "hi" and "en-" in voice:
        return "hi-IN-MadhurNeural"
    return voice


def _synth_edge_fallback(beat: BeatSpec, cfg: PipelineConfig, out_wav: Path) -> Path:
    voice = _resolve_edge_voice(cfg)
    raw = f"edge|{voice}|{cfg.voicestudio_speed}|{beat.narration_hi}"
    key = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
    cache_wav = cfg.cache_dir / "tts" / f"{key}.wav"
    if cache_wav.exists() and cache_wav.stat().st_size > 100:
        out_wav.write_bytes(cache_wav.read_bytes())
        return out_wav

    tmp_mp3 = cfg.job_dir / "audio" / f"{beat.beat_id}_edge.mp3"
    tmp_mp3.parent.mkdir(parents=True, exist_ok=True)
    asyncio.run(_edge_tts_to_mp3(beat.narration_hi, voice, cfg.voicestudio_speed, tmp_mp3))
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(tmp_mp3), "-ar", "44100", "-ac", "1", str(cache_wav)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    out_wav.write_bytes(cache_wav.read_bytes())
    return out_wav


def _synth_rv_direct(beat: BeatSpec, cfg: PipelineConfig, out_wav: Path) -> Path:
    raw = f"rv_omnivoice|{cfg.voicestudio_language}|{beat.narration_hi}"
    key = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
    cache_wav = cfg.cache_dir / "tts" / f"{key}.wav"
    if cache_wav.exists() and cache_wav.stat().st_size > 100:
        out_wav.write_bytes(cache_wav.read_bytes())
        return out_wav
    import sys
    root = Path(__file__).resolve().parent.parent
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from voice.rv_engine import synth_rv_beat
    synth_rv_beat(beat.narration_hi, cfg.voicestudio_language, cache_wav, num_step=12)
    out_wav.write_bytes(cache_wav.read_bytes())
    return out_wav


def _synth_rv_fast_batch(beats: list[BeatSpec], cfg: PipelineConfig) -> dict[str, tuple[Path, float, str]] | None:
    """Fast sub-minute parallel Rv Audio synthesis for pipeline BeatSpec lists."""
    try:
        from .voice.indian_voice_engine import build_rv_audio_fast_track
    except (ImportError, ValueError):
        from voice.indian_voice_engine import build_rv_audio_fast_track

    audio_dir = cfg.job_dir / "audio"
    work_dir = audio_dir / "rv_audio_work"
    summary = build_rv_audio_fast_track(
        [b.narration_hi for b in beats],
        work_dir,
        voice_key="rv_audio" if cfg.voicestudio_language == "hi" else "en_in_male",
        style="hrithik_baritone",
    )
    out: dict[str, tuple[Path, float, str]] = {}
    durs = summary.get("beat_durations_s") or []
    for i, beat in enumerate(beats):
        src_wav = work_dir / f"beat_{i:02d}_master.wav"
        dst_wav = audio_dir / f"{i:02d}_{beat.beat_id}.wav"
        dst_wav.parent.mkdir(parents=True, exist_ok=True)
        dst_wav.write_bytes(src_wav.read_bytes())
        dur = float(durs[i]) if i < len(durs) else _probe_duration_seconds(dst_wav)
        out[beat.beat_id] = (dst_wav, dur, "rv_audio_fast")
    return out


def synthesize_beats(beats: list[BeatSpec], cfg: PipelineConfig, max_workers: int = 8) -> dict[str, tuple[Path, float, str]]:
    """Synthesize beats strictly via sub-minute Rv Audio pipeline with zero generic fallbacks."""
    if cfg.strict_rv_voice_only:
        allowed = ("rv", "rv_audio", "rv_hindi", "rv_english", "366cef60", "Rv Audio", "default")
        if cfg.voicestudio_voice_id not in allowed:
            raise RuntimeError(
                f"Strict Rv Audio policy active: disallowed voice {cfg.voicestudio_voice_id!r}; only Rv Audio is permitted."
            )
        try:
            out = _synth_rv_fast_batch(beats, cfg)
            if not out:
                raise RuntimeError("empty Rv Audio output")
            return out
        except Exception as exc_rv:
            raise RuntimeError(
                f"Strict Rv Audio synthesis failed with no generic TTS fallback allowed: {exc_rv}"
            ) from exc_rv

    results: dict[str, tuple[Path, float, str]] = {}

    def _task(idx: int, beat: BeatSpec) -> tuple[str, Path, float, str]:
        out_wav = cfg.job_dir / "audio" / f"{idx:02d}_{beat.beat_id}.wav"
        _synth_voicestudio(beat, cfg, out_wav)
        dur = _probe_duration_seconds(out_wav)
        return beat.beat_id, out_wav, dur, "voicestudio"

    with ThreadPoolExecutor(max_workers=max(1, min(max_workers, len(beats)))) as pool:
        futs = [pool.submit(_task, i, b) for i, b in enumerate(beats)]
        for fut in as_completed(futs):
            beat_id, wav_path, dur, engine = fut.result()
            results[beat_id] = (wav_path, dur, engine)

    return results
