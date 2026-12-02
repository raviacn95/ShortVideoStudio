"""Original raga meditation loops. Not the YouTube recording.

shortcut: veena is a jawari sample we render, then pitch; swap in a licensed
multisample library when one is available. Each export repeats one seeded
arrangement; pass --seed for another track.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 44100
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "jobs" / "raga-tunes"
SA = 196.0
BODY_S = 80.0
FADE_S = 5.0
LOOP_S = BODY_S - FADE_S
LENGTHS = {"75s": 75, "10m": 600, "30m": 1800, "1h": 3600, "3h": 10800}
GAINS = {"drone": 10 ** (-18 / 20), "veena": 10 ** (-12 / 20), "vocals": 10 ** (-10 / 20), "ambience": 10 ** (-24 / 20)}
RAGAS = {"yaman": [0, 2, 4, 6, 7, 9, 11], "bhairav": [0, 1, 4, 5, 7, 8, 11], "malkauns": [0, 3, 5, 8, 10]}
VOWELS = {
    "aa": (800, 1200, 2500),
    "na": (450, 1400, 2500),
    "om": (520, 900, 2400),
    "hum": (400, 850, 2100),
    "ra": (420, 1700, 2400),
    "ri": (400, 1800, 2500),
}
ASK = {
    "yaman": [[(0, 0.7), (2, 0.45), (4, 0.55), (6, 1.0)], [(2, 0.6), (4, 0.5), (7, 0.7), (11, 1.1)]],
    "bhairav": [[(0, 0.8), (1, 0.7), (4, 0.6), (5, 1.1)], [(1, 0.7), (4, 0.5), (7, 0.8), (8, 1.0)]],
    "malkauns": [[(0, 0.8), (3, 0.6), (5, 0.6), (8, 1.1)], [(3, 0.6), (5, 0.5), (8, 0.7), (10, 1.1)]],
}
ANSWER = {
    "yaman": [[(11, 0.6), (9, 0.45), (7, 0.5), (4, 0.9)], [(7, 0.6), (6, 0.4), (4, 0.5), (0, 1.2)]],
    "bhairav": [[(8, 0.7), (7, 0.45), (5, 0.5), (1, 1.1)], [(7, 0.6), (4, 0.5), (1, 0.6), (0, 1.2)]],
    "malkauns": [[(10, 0.6), (8, 0.5), (5, 0.5), (3, 1.0)], [(8, 0.6), (5, 0.45), (3, 0.5), (0, 1.2)]],
}
ALAAP = {
    "yaman": [[("aa", 4, 1.5), ("na", 6, 1.2), ("om", 7, 1.6)], [("hum", 9, 1.4), ("ra", 7, 1.1), ("aa", 4, 1.5)]],
    "bhairav": [[("aa", 1, 1.6), ("om", 4, 1.3), ("na", 8, 1.5)], [("ra", 5, 1.2), ("hum", 1, 1.4), ("om", 0, 1.6)]],
    "malkauns": [[("aa", 3, 1.5), ("na", 5, 1.2), ("om", 8, 1.6)], [("hum", 10, 1.3), ("ra", 5, 1.2), ("aa", 0, 1.6)]],
}


def _hz(degree: float) -> float:
    return SA * (2 ** (degree / 12))


def _peak(audio: np.ndarray) -> np.ndarray:
    peak = float(np.max(np.abs(audio))) or 1.0
    return audio / peak


def _ks(freq: float, seconds: float, rng: np.random.Generator) -> np.ndarray:
    n = int(SR * seconds)
    cap = int(SR / 60) + 8
    buf = np.zeros(cap, np.float32)
    period = max(2, int(SR / freq))
    buf[:period] = rng.uniform(-1, 1, period).astype(np.float32) * np.linspace(1, 0.25, period, dtype=np.float32)
    out = np.empty(n, np.float32)
    idx = 0
    for i in range(n):
        ip = max(2, int(SR / freq))
        s1 = buf[(idx - ip) % cap]
        s2 = buf[(idx - ip - 1) % cap]
        sample = 0.5 * (s1 + s2)
        if abs(sample) > 0.22:
            sample = np.tanh(sample * 1.6)
        buf[idx] = 0.994 * sample
        idx = (idx + 1) % cap
        out[i] = sample
    attack = np.minimum(1, np.arange(n) / 180)
    return out * attack * np.exp(-np.linspace(0, 2.6, n)).astype(np.float32)


def _sample_bank(rng: np.random.Generator) -> np.ndarray:
    path = OUT / "samples" / "veena_sa.npy"
    if path.exists():
        return np.load(path)
    note = _ks(SA, 2.2, rng)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.save(path, note)
    return note


def _play(sample: np.ndarray, f_from: float, f_to: float, seconds: float) -> np.ndarray:
    n = int(SR * seconds)
    out = np.empty(n, np.float32)
    loop_a, loop_b = int(0.18 * SR), int(0.7 * SR)
    pos = 0.0
    looping = False
    for i in range(n):
        glide = min(1.0, i / (0.2 * SR))
        freq = f_from * ((f_to / f_from) ** glide)
        pos += freq / SA
        if not looping and pos >= loop_a:
            looping = True
        if looping and pos >= loop_b:
            pos = loop_a + (pos - loop_b)
        i0 = min(int(pos), sample.size - 2)
        frac = pos - i0
        out[i] = sample[i0] * (1 - frac) + sample[i0 + 1] * frac
    return out * np.exp(-np.linspace(0, 1.6, n)).astype(np.float32)


def _lay(buf: np.ndarray, start: int, note: np.ndarray, gain: float = 1.0) -> None:
    end = min(buf.size, start + note.size)
    if start >= buf.size or end <= start:
        return
    buf[start:end] += note[: end - start] * gain


def _veena(name: str, sample: np.ndarray, n: int, rng: np.random.Generator) -> np.ndarray:
    buf = np.zeros(n, np.float32)
    t = 8.0
    prev = _hz(0)
    while t < BODY_S - 8:
        for phrase in (ASK[name][int(rng.integers(0, 2))], ANSWER[name][int(rng.integers(0, 2))]):
            for degree, beats in phrase:
                dur = beats * 0.85
                dest = _hz(degree)
                _lay(buf, int(t * SR), _play(sample, prev, dest, dur))
                prev = dest
                t += dur + 0.08
            t += 0.35
        t += 6.5
    return buf


def _sing(syllable: str, f_from: float, f_to: float, seconds: float, female: bool) -> np.ndarray:
    n = int(SR * seconds)
    t = np.arange(n) / SR
    glide = np.minimum(1, t / 0.4) ** 0.8
    base = f_from * ((f_to / max(f_from, 1)) ** glide)
    base = base * (1 + (0.012 if female else 0.008) * np.sin(2 * np.pi * 5.2 * t) * glide)
    if not female:
        base *= 0.5
    phase = np.cumsum(base) / SR
    formants = VOWELS["aa" if syllable == "ha" else syllable]
    scale = 1.12 if female else 0.86
    y = np.zeros(n, np.float32)
    for k in range(1, 18):
        amp = 0.0
        for formant in formants:
            center = formant * scale
            amp += np.exp(-0.5 * ((base * k - center) / (center * 0.09)) ** 2)
        y += np.sin(2 * np.pi * k * phase).astype(np.float32) * (amp * (0.62 ** (k - 1))).astype(np.float32)
    if syllable in {"ha", "om"}:
        y += np.random.default_rng(1).uniform(-1, 1, n).astype(np.float32) * np.exp(-t * 18) * 0.08
    env = np.minimum(1, t / 0.12) * np.minimum(1, (seconds - t) / 0.18)
    return y * env.astype(np.float32)


def _vocals(name: str, n: int, rng: np.random.Generator) -> np.ndarray:
    female = np.zeros(n, np.float32)
    male = np.zeros(n, np.float32)
    t = 16.0
    while t < BODY_S - 12:
        line = ALAAP[name][int(rng.integers(0, 2))]
        prev = _hz(line[0][1]) 
        for syllable, degree, beats in line:
            dest = _hz(degree) * 2
            _lay(female, int(t * SR), _sing(syllable, prev, dest, beats * 0.9, True))
            prev = dest
            t += beats * 0.9
        _lay(male, int((t - 1.2) * SR), _sing("om", _hz(0), _hz(0), 2.2, False), 0.7)
        t += 8.0
    return female + male * 0.55


def _ambience(kind: str, n: int, rng: np.random.Generator) -> np.ndarray:
    t = np.arange(n) / SR
    wind = rng.uniform(-1, 1, n).astype(np.float32)
    wind = np.convolve(wind, np.ones(80) / 80, mode="same").astype(np.float32)
    bed = wind * (0.25 + 0.08 * np.sin(2 * np.pi * 0.05 * t)).astype(np.float32)
    out = bed * 0.15
    if kind == "morning":
        out += _chirps(n, rng) + _bells(n)
    elif kind == "rain":
        rain = np.convolve(rng.uniform(-1, 1, n).astype(np.float32), np.ones(8) / 8, mode="same")
        out = rain * 0.35 + _thunder(n, rng)
    elif kind == "forest":
        out += bed * 0.1 + _chirps(n, rng) * 0.3
    else:
        pulse = (np.sin(2 * np.pi * 26 * t) > 0.55).astype(np.float32)
        out += (np.sin(2 * np.pi * 4100 * t) * pulse * 0.08).astype(np.float32)
    return out.astype(np.float32)


def _chirps(n: int, rng: np.random.Generator) -> np.ndarray:
    out = np.zeros(n, np.float32)
    for start in rng.uniform(6, BODY_S - 8, 14):
        m = int(0.18 * SR)
        f = np.linspace(rng.uniform(2400, 3200), rng.uniform(3600, 4600), m)
        phase = np.cumsum(f) / SR
        chirp = np.sin(2 * np.pi * phase).astype(np.float32) * np.exp(-np.linspace(0, 5, m)).astype(np.float32)
        _lay(out, int(start * SR), chirp, 0.25)
    return out


def _bells(n: int) -> np.ndarray:
    out = np.zeros(n, np.float32)
    for start in (18.0, 46.0):
        m = int(2.5 * SR)
        tt = np.arange(m) / SR
        tone = sum(np.sin(2 * np.pi * f * tt) * amp for f, amp in ((280, 0.4), (690, 0.2), (1120, 0.1)))
        _lay(out, int(start * SR), (tone * np.exp(-tt * 1.6)).astype(np.float32), 0.2)
    return out


def _thunder(n: int, rng: np.random.Generator) -> np.ndarray:
    out = np.zeros(n, np.float32)
    m = int(3.0 * SR)
    burst = np.convolve(rng.uniform(-1, 1, m).astype(np.float32), np.ones(400) / 400, mode="same")
    _lay(out, int(36 * SR), burst * np.exp(-np.linspace(0, 3, m)).astype(np.float32), 0.3)
    return out


def _drone(n: int, fifth: int) -> np.ndarray:
    t = np.arange(n) / SR
    pa = _hz(fifth)
    tone = np.sin(2 * np.pi * SA * t) * 0.34
    tone += np.sin(2 * np.pi * SA * 2 * t) * 0.12
    tone += np.sin(2 * np.pi * pa * t) * 0.22
    tone += np.sin(2 * np.pi * SA * 0.5 * t) * 0.2
    return tone.astype(np.float32)


def _duck(veena: np.ndarray, vocals: np.ndarray) -> np.ndarray:
    win = np.ones(int(0.06 * SR)) / int(0.06 * SR)
    env = np.convolve(np.abs(vocals), win, mode="same")
    peak = float(np.max(env)) or 1.0
    return veena * (1 - 0.32 * np.clip(env / peak, 0, 1)).astype(np.float32)


def _master(mix: np.ndarray) -> np.ndarray:
    y = np.empty_like(mix)
    prev_x = prev_y = 0.0
    for i, sample in enumerate(mix):
        prev_y = sample - prev_x + 0.995 * prev_y
        prev_x = sample
        y[i] = prev_y
    y = np.tanh(y * 1.15).astype(np.float32)
    return (_peak(y) * 0.89).astype(np.float32)


def _loop(body: np.ndarray) -> np.ndarray:
    fade = int(FADE_S * SR)
    out = body[:-fade].copy()
    w = np.linspace(0, 1, fade, dtype=np.float32)
    out[:fade] = body[:fade] * w + body[-fade:] * (1 - w)
    assert abs(float(out[0]) - float(body[-fade])) < 1e-5
    assert abs(float(out[-1]) - float(body[-fade - 1])) < 1e-5
    return out


def _render(name: str, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(BODY_S * SR)
    sample = _sample_bank(np.random.default_rng(7))
    fifth = RAGAS[name][min(4, len(RAGAS[name]) - 1)]
    veena = _veena(name, sample, n, rng)
    vocals = _vocals(name, n, rng)
    ducked = _duck(veena, vocals)
    packs = ["morning", "rain", "forest", "night"]
    mix = (
        _peak(_drone(n, fifth)) * GAINS["drone"]
        + _peak(ducked) * GAINS["veena"]
        + _peak(vocals) * GAINS["vocals"]
        + _peak(_ambience(packs[seed % 4], n, rng)) * GAINS["ambience"]
    )
    return _master(mix.astype(np.float32))


def _wav(path: Path, audio: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "w") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SR)
        handle.writeframes((audio * 32767).astype(np.int16).tobytes())


def _mp3(wav: Path, dest: Path, seconds: int) -> None:
    if dest.exists() and dest.stat().st_size > 1000:
        return
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    if seconds > LOOP_S + 1:
        cmd += ["-stream_loop", "-1"]
    cmd += ["-i", str(wav), "-t", str(seconds), "-c:a", "libmp3lame", "-b:a", "128k", str(dest)]
    subprocess.run(cmd, check=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=11)
    args = parser.parse_args()
    made = []
    for index, name in enumerate(RAGAS):
        wav = OUT / f"{name}_loop.wav"
        if not wav.exists():
            _wav(wav, _loop(_render(name, args.seed + index)))
        with wave.open(str(wav)) as handle:
            assert abs(handle.getnframes() / SR - LOOP_S) < 0.01
        for label, seconds in LENGTHS.items():
            dest = OUT / f"{name}_{label}.mp3"
            _mp3(wav, dest, seconds)
            made.append(str(dest))
    note = {
        "files": made,
        "mix_db": {"drone": -18, "veena": -12, "vocals": -10, "ambience": -24},
        "style": "original tanpura, sampled veena phrases, wordless alaap, nature bed, seamless loop",
        "source": "original synthesis, not the audio from the reference video",
    }
    (OUT / "tunes.json").write_text(json.dumps(note, indent=2), encoding="utf-8")
    print(json.dumps({"loops": LOOP_S, "files": len(made)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
