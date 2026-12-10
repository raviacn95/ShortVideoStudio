from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from studio.ffmpeg import run

_UPLIFTING = "0.05*sin(2*PI*262*t)+0.03*sin(2*PI*392*t)+0.02*sin(2*PI*523*t)"
_CALM = "0.04*sin(2*PI*196*t)+0.03*sin(2*PI*294*t)"


def mood_of(script: dict[str, Any]) -> str:
    blob = " ".join(str(beat.get("emotion") or "") for beat in script.get("beats") or []).lower()
    if any(word in blob for word in ("calm", "quiet", "sad", "narrat")):
        return "calm"
    return "uplifting"


def write_ambience(dest: Path, seconds: float, windows: list[tuple[float, float, list[str]]] | None = None) -> dict[str, Any]:
    import numpy as np

    sr = 48000
    length = max(seconds, 0.4)
    n = int(length * sr)
    noise = np.random.default_rng(11).normal(0, 1, n).astype(np.float32)
    wind = np.empty(n, dtype=np.float32)
    acc = 0.0
    for i, sample in enumerate(noise):
        acc = acc * 0.992 + float(sample) * 0.008
        wind[i] = acc
    birds = np.zeros(n, dtype=np.float32)
    times = np.arange(n) / sr
    start = 0.8
    step = 0
    while start < length:
        if windows is not None and not any(a <= start < b and "birds" in cues for a, b, cues in windows):
            start += 3.1
            step += 1
            continue
        freq = 1760 if step % 2 == 0 else 2340
        i0 = int(start * sr)
        i1 = min(n, i0 + int(0.16 * sr))
        local = times[i0:i1] - start
        birds[i0:i1] += np.sin(2 * np.pi * freq * local) * np.exp(-local * 16)
        j0 = int((start + 0.55) * sr)
        j1 = min(n, j0 + int(0.1 * sr))
        if j1 > j0:
            later = times[j0:j1] - (start + 0.55)
            birds[j0:j1] += np.sin(2 * np.pi * (freq + 380) * later) * np.exp(-later * 20) * 0.45
        start += 3.1
        step += 1
    gain = np.ones(n, dtype=np.float32)
    chime = np.zeros(n, dtype=np.float32)
    rustle = np.zeros(n, dtype=np.float32)
    if windows:
        for start_s, end_s, cues in windows:
            sl = slice(int(start_s * sr), min(n, int(end_s * sr)))
            if "gust" in cues:
                gain[sl] = 1.8
            if "fade" in cues:
                span = max(gain[sl].shape[0], 1)
                gain[sl] *= np.linspace(1, 0.2, span, dtype=np.float32)
            if "chime" in cues:
                i0 = int(start_s * sr)
                i1 = min(n, i0 + int(0.7 * sr))
                local = times[i0:i1] - start_s
                env = np.exp(-local * 3.2)
                chime[i0:i1] += (np.sin(2 * np.pi * 880 * local) + 0.35 * np.sin(2 * np.pi * 1320 * local)) * env
            if "rustle" in cues:
                rustle[sl] = np.random.default_rng(3).normal(0, 0.15, gain[sl].shape[0]).astype(np.float32)
    wind = wind * gain
    mix = np.clip(wind * 0.8 + birds * 0.22 + chime * 0.18 + rustle * 0.12, -1, 1)
    stereo = np.column_stack([mix, mix * 0.9])
    _write_wav(dest, stereo)
    return _license(dest, "cheerful", "wind-birds")


def mix_filters(
    duration: float,
    voice_af: str,
    music_db: float,
    effects_db: float,
    *,
    music: bool,
    sfx: bool,
    ambience: bool,
    sidechain: bool,
    whoosh_cuts: list[float] | None = None,
    sfx_layers: list[tuple[int, list[float], float, str]] | None = None,
    ambience_af: str | None = None,
    final_lufs: float = -14.0,
) -> list[str]:
    whoosh_cuts = whoosh_cuts or []
    sfx_layers = sfx_layers or []
    if sidechain and music:
        filters = [f"[1:a]atrim=0:{duration:.3f},asetpts=PTS-STARTPTS,asplit=2[vsrc][sc]"]
    else:
        filters = [f"[1:a]atrim=0:{duration:.3f},asetpts=PTS-STARTPTS[vsrc]"]
    filters.append(f"[vsrc]{voice_af}[voice]")
    labels = ["[voice]"]
    idx = 2
    if music:
        if sidechain:
            # The bed is already quiet. A second -22 dB cut makes the gaps read as silence.
            filters.append(f"[{idx}:a]atrim=0:{duration:.3f},asetpts=PTS-STARTPTS,aresample=48000[mus]")
            filters.append("[mus][sc]sidechaincompress=threshold=0.05:ratio=8:attack=20:release=250:makeup=8[music]")
        else:
            filters.append(f"[{idx}:a]atrim=0:{duration:.3f},asetpts=PTS-STARTPTS,volume={music_db:.1f}dB,aresample=48000[mus]")
            filters.append("[mus]anull[music]")
        labels.append("[music]")
        idx += 1
    if sfx:
        filters.append(f"[{idx}:a]atrim=0:0.4,asetpts=PTS-STARTPTS,volume=-8dB,aresample=48000[sfx]")
        labels.append("[sfx]")
        idx += 1
    if ambience:
        filters.append(f"[{idx}:a]atrim=0:{duration:.3f},asetpts=PTS-STARTPTS,{ambience_af or f'highpass=f=140,volume={effects_db:.1f}dB'},aresample=48000[air]")
        labels.append("[air]")
        idx += 1
    if whoosh_cuts:
        filters.extend(_sfx_chain(idx, whoosh_cuts, effects_db, "whoosh"))
        labels.append("[whoosh]")
        idx += 1
    for input_idx, cuts, db, tag in sfx_layers:
        if not cuts:
            continue
        filters.extend(_sfx_chain(input_idx, cuts, db, tag))
        labels.append(f"[{tag}]")
    if len(labels) == 1:
        filters.append("[voice]anull[aout]")
    else:
        filters.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=first:dropout_transition=0:normalize=0,loudnorm=I={final_lufs:g}:TP=-1.5:LRA=11,alimiter=limit=0.71:level=false[aout]")
    return filters


def _sfx_chain(idx: int, cuts: list[float], effects_db: float, tag: str) -> list[str]:
    def one(label: str, cut: float, out: str) -> str:
        delay = max(0, int((cut - 0.08) * 1000))
        return f"{label}adelay={delay}|{delay},volume={effects_db:.1f}dB,aresample=48000{out}"

    out = f"[{tag}]"
    if len(cuts) == 1:
        return [one(f"[{idx}:a]", cuts[0], out)]
    rows = [f"[{idx}:a]asplit={len(cuts)}" + "".join(f"[w{i}]" for i in range(len(cuts)))]
    for index, cut in enumerate(cuts):
        rows.append(one(f"[w{index}]", cut, f"[wd{index}]"))
    rows.append("".join(f"[wd{i}]" for i in range(len(cuts))) + f"amix=inputs={len(cuts)}:duration=longest:dropout_transition=0:normalize=0{out}")
    return rows


def write_whoosh(dest: Path) -> None:
    """Short original whoosh. Pink noise, not a sampled recording."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    run([
        "-f", "lavfi", "-i",
        "anoisesrc=color=pink:sample_rate=48000:amplitude=0.35:d=0.28,highpass=f=700,lowpass=f=4500,afade=t=in:st=0:d=0.015,afade=t=out:st=0.05:d=0.23",
        "-c:a", "pcm_s16le", str(dest),
    ])


def write_bed(dest: Path, seconds: float, mood: str) -> dict[str, Any]:
    dest.parent.mkdir(parents=True, exist_ok=True)
    rise = f"(0.4+0.6*t/{max(seconds, 0.4):.3f})"
    expr = _CALM if mood == "calm" else f"{rise}*({_UPLIFTING})"
    run([
        "-f", "lavfi",
        "-i", f"aevalsrc={expr}:s=48000:d={max(seconds, 0.4):.3f}",
        "-c:a", "pcm_s16le",
        str(dest),
    ])
    return _license(dest, mood, "music")


def _license(dest: Path, mood: str, kind: str) -> dict[str, Any]:
    lic = {
        "source": "original",
        "license": "original",
        "commercial_use": True,
        "noncommercial": False,
        "mood": mood,
        "kind": kind,
    }
    dest.with_suffix(".license.json").write_text(json.dumps(lic, indent=2), encoding="utf-8")
    return lic


def _write_wav(dest: Path, stereo) -> None:
    import wave

    dest.parent.mkdir(parents=True, exist_ok=True)
    pcm = (stereo * 32767).astype("int16").tobytes()
    with wave.open(str(dest), "wb") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(48000)
        handle.writeframes(pcm)
