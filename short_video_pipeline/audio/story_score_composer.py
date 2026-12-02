"""
story_score_composer.py — Story-Adaptive Cinematic Score & Soundscape Composer
================================================================================
Procedurally composes a non-irritating, warm, studio-grade 48kHz stereo score
tailored beat-by-beat to a documentary's exact story arc and beat durations.

Design principles (Zero-Irritation & High-Retention):
1. Warmth First: All pads/pulses are low-pass sculpted (<750Hz) with zero harsh
   2kHz-6kHz screech, leaving a wide vocal pocket for the baritone narrator.
2. 5-Act Emotional Arc:
   - Act 1 (Hook): Sub-bass gravity + impact hit at 0.0s
   - Act 2 (Context): Muted rhythmic pulse (heartbeat/telemetry)
   - Act 3 (Escalation): Harmonic tension rise + riser into the climax
   - Act 4 (Reveal): Lush Interstellar-style major-7th / Dorian bloom
   - Act 5 (Payoff & Loop): Inspiring resolution returning cleanly to root
3. Beat-Synced SFX: Automatically aligns real cinema impacts, risers, sub-hits,
   and whooshes from assets/sfx/ to exact story beat boundaries.
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import List, Tuple

import numpy as np
import soundfile as sf
from scipy import signal


SR = 48000


def _midi_to_hz(midi: float) -> float:
    return 440.0 * (2.0 ** ((midi - 69.0) / 12.0))


def _lowpass(audio: np.ndarray, cutoff_hz: float, order: int = 4) -> np.ndarray:
    nyq = 0.5 * SR
    norm = min(0.99, max(0.001, cutoff_hz / nyq))
    b, a = signal.butter(order, norm, btype="low", analog=False)
    return signal.filtfilt(b, a, audio, axis=0)


def _highpass(audio: np.ndarray, cutoff_hz: float, order: int = 2) -> np.ndarray:
    nyq = 0.5 * SR
    norm = min(0.99, max(0.001, cutoff_hz / nyq))
    b, a = signal.butter(order, norm, btype="high", analog=False)
    return signal.filtfilt(b, a, audio, axis=0)


def _warm_pad_chord(
    freqs: List[float],
    duration_s: float,
    detune_cents: float = 6.0,
) -> np.ndarray:
    """Generates a lush, warm stereo analog pad chord with zero harshness."""
    n = int(duration_s * SR)
    t = np.linspace(0.0, duration_s, n, endpoint=False)
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)

    detune_ratio = 2.0 ** (detune_cents / 1200.0)
    for idx, f in enumerate(freqs):
        # Fundamental sine + soft 2nd harmonic + gentle warm triangle-like 3rd
        for mult, amp in [(1.0, 0.65), (2.0, 0.22), (3.0, 0.07)]:
            f_l = f * mult * (detune_ratio if idx % 2 == 0 else 1.0 / detune_ratio)
            f_r = f * mult * (1.0 / detune_ratio if idx % 2 == 0 else detune_ratio)
            # Slow organic LFO shimmer (0.18 Hz)
            lfo_l = 1.0 + 0.08 * np.sin(2.0 * np.pi * 0.18 * t + idx)
            lfo_r = 1.0 + 0.08 * np.cos(2.0 * np.pi * 0.16 * t + idx)
            left += amp * lfo_l * np.sin(2.0 * np.pi * f_l * t)
            right += amp * lfo_r * np.sin(2.0 * np.pi * f_r * t)

    stereo = np.stack([left, right], axis=1)
    # Smooth fade in/out for seamless crossfades between beats
    fade = min(int(0.45 * SR), n // 3)
    if fade > 0:
        win_in = np.linspace(0.0, 1.0, fade)[:, None]
        win_out = np.linspace(1.0, 0.0, fade)[:, None]
        stereo[:fade] *= win_in
        stereo[-fade:] *= win_out

    stereo = _lowpass(stereo, 680.0, order=4)
    peak = np.max(np.abs(stereo)) + 1e-9
    return stereo / peak


def _warm_pulse_layer(
    root_hz: float,
    total_dur: float,
    bpm: float,
    beat_starts: List[float],
    beat_durations: List[float],
) -> np.ndarray:
    """
    Creates a subtle, deep, muted rhythmic pulse (like a warm Hans Zimmer bass pulse)
    that accelerates momentum in Acts 2-4 without ever sounding shrill.
    """
    n = int(total_dur * SR)
    out = np.zeros((n, 2), dtype=np.float64)
    step_s = 60.0 / bpm / 2.0  # 8th-note gentle pulse

    # Active from Beat 2 through Beat 8
    start_active = beat_starts[1] if len(beat_starts) > 1 else 0.0
    end_active = (beat_starts[-1] + beat_durations[-1] * 0.6) if len(beat_starts) > 2 else total_dur

    pulse_len = int(0.16 * SR)
    pt = np.linspace(0.0, 0.16, pulse_len, endpoint=False)
    env = np.exp(-pt * 18.0) * (1.0 - np.exp(-pt * 180.0))
    tone = (
        0.75 * np.sin(2.0 * np.pi * root_hz * pt)
        + 0.25 * np.sin(2.0 * np.pi * (root_hz * 2.0) * pt)
    ) * env

    t_pos = start_active
    step_idx = 0
    while t_pos < end_active:
        idx = int(t_pos * SR)
        if idx + pulse_len < n:
            # Subtle accent on downbeats
            accent = 1.0 if (step_idx % 4 == 0) else 0.45
            pan_l = 0.55 if (step_idx % 2 == 0) else 0.45
            pan_r = 1.0 - pan_l
            out[idx : idx + pulse_len, 0] += tone * accent * pan_l
            out[idx : idx + pulse_len, 1] += tone * accent * pan_r
        t_pos += step_s
        step_idx += 1

    out = _lowpass(out, 280.0, order=4)
    peak = np.max(np.abs(out)) + 1e-9
    return out / peak


def _felt_piano_motif(
    notes_midi: List[int],
    start_s: float,
    end_s: float,
    total_n: int,
    step_s: float = 0.75,
) -> np.ndarray:
    """
    Soft, intimate felt-piano / warm Rhodes bell motif for Reveal & Payoff acts.
    """
    out = np.zeros((total_n, 2), dtype=np.float64)
    note_dur = 1.6
    nl = int(note_dur * SR)
    nt = np.linspace(0.0, note_dur, nl, endpoint=False)
    env = np.exp(-nt * 2.6) * (1.0 - np.exp(-nt * 120.0))

    t_pos = start_s
    i = 0
    while t_pos < end_s - 0.5:
        hz = _midi_to_hz(notes_midi[i % len(notes_midi)])
        sig = (
            0.80 * np.sin(2.0 * np.pi * hz * nt)
            + 0.16 * np.sin(2.0 * np.pi * (hz * 2.0) * nt)
            + 0.04 * np.sin(2.0 * np.pi * (hz * 3.0) * nt)
        ) * env
        idx = int(t_pos * SR)
        if idx + nl < total_n:
            pan = 0.35 + 0.3 * ((i % 3) / 2.0)
            out[idx : idx + nl, 0] += sig * (1.0 - pan)
            out[idx : idx + nl, 1] += sig * pan
        t_pos += step_s
        i += 1

    out = _lowpass(out, 1400.0, order=2)
    peak = np.max(np.abs(out)) + 1e-9
    return out / peak


def _load_sfx(path: Path, gain: float = 1.0, lowpass_hz: float = 1800.0) -> np.ndarray:
    if not path.exists():
        return np.zeros((0, 2), dtype=np.float64)
    data, orig_sr = sf.read(str(path), always_2d=True)
    if orig_sr != SR:
        num = int(len(data) * SR / orig_sr)
        data = signal.resample(data, num, axis=0)
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    elif data.shape[1] > 2:
        data = data[:, :2]
    data = _lowpass(data, lowpass_hz, order=2)
    peak = np.max(np.abs(data)) + 1e-9
    return (data / peak) * gain


def _place_sfx(buf: np.ndarray, sfx: np.ndarray, time_s: float) -> None:
    if len(sfx) == 0:
        return
    idx = max(0, int(time_s * SR))
    end = min(len(buf), idx + len(sfx))
    if end > idx:
        buf[idx:end] += sfx[: end - idx]


def compose_story_score(
    story_theme: str,
    beat_durations: List[float],
    output_path: Path,
    sfx_dir: Path = Path("assets/sfx"),
) -> Path:
    """
    Composes a complete story-synchronized 48kHz stereo cinematic score.

    Themes:
      - "ai_cosmic_thriller": D Minor / Dorian futuristic tech mystery -> AI awakening
      - "lunar_odyssey_epic": C Minor / Eb Major monumental space exploration -> Moon base
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    total_dur = float(sum(beat_durations)) + 0.5
    total_n = int(total_dur * SR)

    beat_starts: List[float] = []
    cur = 0.0
    for d in beat_durations:
        beat_starts.append(cur)
        cur += d

    if story_theme == "ai_cosmic_thriller":
        # D Minor -> BbMaj7 -> Gm9 -> A7sus4 -> Dm(add9) -> C6 -> BbMaj7 -> Dm9
        chords_midi = [
            [38, 45, 50, 57],        # Beat 1: Dm power cosmic hook
            [38, 45, 53, 57],        # Beat 2: Dm (latency danger)
            [34, 46, 53, 57],        # Beat 3: Bbmaj7 (FLIP rover reveal)
            [31, 43, 50, 53, 57],    # Beat 4: Gm9 (-130°C freeze)
            [33, 45, 50, 52, 57],    # Beat 5: A7sus4 (LiDAR + LLM tension)
            [34, 46, 53, 57, 62],    # Beat 6: Bbmaj9 (Shackleton crater bloom)
            [36, 48, 55, 60, 64],    # Beat 7: Cmaj7 (20 payloads epic)
            [38, 50, 57, 62, 64],    # Beat 8: Dm9 (autonomous future)
            [38, 45, 50, 57],        # Beat 9: Dm root (seamless loop!)
        ]
        pulse_root_hz = _midi_to_hz(38)  # D2
        bpm = 108.0
        motif_notes = [62, 69, 65, 64, 62, 69, 72, 69]  # D4 A4 F4 E4 ...
    elif story_theme == "investigative_crime":
        # LEMMiNO / Nexpo / SR Pay inspired dark investigative minor progression:
        # Am(no3) -> Fmaj7 -> Dm9 -> E7sus4 -> Fdim/A -> Dm6 -> E7 -> Am(add9)
        chords_midi = [
            [33, 40, 45, 52],        # Beat 1: Am5 ominous cold-open drone
            [33, 45, 48, 52],        # Beat 2: Am somber setup
            [29, 41, 48, 52],        # Beat 3: Fmaj7 quiet suspicion
            [38, 45, 50, 53],        # Beat 4: Dm7 tension escalation
            [40, 45, 50, 52],        # Beat 5: E7sus4 fugitive mystery
            [33, 45, 48, 53],        # Beat 6: Am(b6) hidden years
            [38, 44, 50, 53],        # Beat 7: Ddim / forensic tech turn
            [40, 47, 52, 56],        # Beat 8: E7 reveal pressure
            [33, 40, 48, 52],        # Beat 9: Am sombre resolution -> seamless loop
        ]
        pulse_root_hz = _midi_to_hz(33)  # A1 deep sub pulse
        bpm = 68.0
        motif_notes = [57, 64, 60, 59, 57, 65, 64, 56]  # A3 E4 C4 B3 A3 F4 E4 G#3
    else:
        # "lunar_odyssey_epic": C Minor -> AbMaj7 -> Fm9 -> G7sus4 -> EbMaj7 -> Bbadd9 -> Cm9
        chords_midi = [
            [36, 43, 48, 55],        # Beat 1: Cm monumental hook
            [36, 43, 51, 55],        # Beat 2: Cm (Shackleton South Pole)
            [32, 44, 51, 55],        # Beat 3: Abmaj7 (40kW nuclear dark)
            [29, 41, 48, 51, 55],    # Beat 4: Fm9 (100-tonne Starship)
            [31, 43, 48, 50, 55],    # Beat 5: G7sus4 (regolith 3D printing)
            [39, 46, 51, 55, 58],    # Beat 6: Ebmaj7 (Pressurized rover bloom)
            [34, 46, 53, 58, 62],    # Beat 7: Bbadd9 (Water ice -> fuel)
            [32, 44, 51, 55, 60],    # Beat 8: Abmaj9 (Mars gas station)
            [36, 43, 48, 55],        # Beat 9: Cm root (seamless loop!)
        ]
        pulse_root_hz = _midi_to_hz(36)  # C2
        bpm = 94.0
        motif_notes = [60, 67, 63, 62, 60, 67, 70, 67]  # C4 G4 Eb4 D4 ...

    # 1. Assemble Warm Pad Progression
    pad_buf = np.zeros((total_n, 2), dtype=np.float64)
    overlap = 0.40
    for i, dur in enumerate(beat_durations):
        chord = chords_midi[i % len(chords_midi)]
        freqs = [_midi_to_hz(m) for m in chord]
        seg_dur = dur + (overlap if i < len(beat_durations) - 1 else 0.4)
        seg = _warm_pad_chord(freqs, seg_dur)
        start_idx = int(beat_starts[i] * SR)
        end_idx = min(total_n, start_idx + len(seg))
        if end_idx > start_idx:
            pad_buf[start_idx:end_idx] += seg[: end_idx - start_idx]

    # 2. Assemble Rhythmic Heartbeat / Telemetry Pulse
    pulse_buf = _warm_pulse_layer(pulse_root_hz, total_dur, bpm, beat_starts, beat_durations)

    # 3. Assemble Felt Piano / Bell Reveal Motif (Acts 4-5: Beats 6-9)
    reveal_start = beat_starts[5] if len(beat_starts) > 5 else total_dur * 0.5
    motif_buf = _felt_piano_motif(motif_notes, reveal_start, total_dur - 0.5, total_n, step_s=0.68)

    # 4. Place Beat-Synced Warm SFX
    sfx_buf = np.zeros((total_n, 2), dtype=np.float64)
    impact = _load_sfx(sfx_dir / "cinema_impact.wav", gain=0.68, lowpass_hz=950.0)
    sub_hit = _load_sfx(sfx_dir / "sub_hit.wav", gain=0.75, lowpass_hz=620.0)
    riser = _load_sfx(sfx_dir / "riser.wav", gain=0.38, lowpass_hz=1500.0)
    whoosh = _load_sfx(sfx_dir / "whoosh.wav", gain=0.22, lowpass_hz=1200.0)
    stamp = _load_sfx(sfx_dir / "stamp_thud.wav", gain=0.52, lowpass_hz=950.0)
    t_pulse = _load_sfx(sfx_dir / "tension_pulse.wav", gain=0.34, lowpass_hz=720.0)
    dark_ping = _load_sfx(sfx_dir / "chime.wav", gain=0.18, lowpass_hz=900.0)

    # Hook impact at 0.0s
    _place_sfx(sfx_buf, impact, 0.02)
    # Transition whooshes on Act boundaries
    if len(beat_starts) > 2:
        _place_sfx(sfx_buf, whoosh, max(0.0, beat_starts[2] - 0.15))
    if story_theme == "investigative_crime":
        # Crime-Tak / SR Pay dynamic tension: pre-twist silence gap + tactile dossier thuds + cyber ping
        for b_stamp in (1, 3, 5, 9):
            if len(beat_starts) > b_stamp:
                _place_sfx(sfx_buf, stamp, beat_starts[b_stamp])
        if len(beat_starts) > 6:
            _place_sfx(sfx_buf, t_pulse, beat_starts[6])
            _place_sfx(sfx_buf, dark_ping, beat_starts[6] + 0.15)
            riser_dur = len(riser) / SR if len(riser) else 1.5
            _place_sfx(sfx_buf, riser, max(0.0, beat_starts[7] - riser_dur + 0.1))
            # Dramatic pre-reveal pad duck right before Beat 8 Secret SMS twist!
            duck_end = min(total_n, int(beat_starts[7] * SR))
            duck_start = max(0, duck_end - int(0.45 * SR))
            if duck_end > duck_start:
                pad_buf[duck_start:duck_end] *= 0.18
                pulse_buf[duck_start:duck_end] *= 0.12
            _place_sfx(sfx_buf, sub_hit, beat_starts[7])
        if len(beat_starts) > 8:
            _place_sfx(sfx_buf, sub_hit, beat_starts[8])
        if len(beat_starts) > 10:
            _place_sfx(sfx_buf, impact, beat_starts[10])
    else:
        # Riser leading into Act 4 Climax (Beat 6) + Sub Hit on Beat 6 downbeat
        if len(beat_starts) > 5:
            riser_dur = len(riser) / SR if len(riser) else 1.5
            _place_sfx(sfx_buf, riser, max(0.0, beat_starts[5] - riser_dur + 0.1))
            _place_sfx(sfx_buf, sub_hit, beat_starts[5])
        # Final payoff sub-hit on Beat 8
        if len(beat_starts) > 7:
            _place_sfx(sfx_buf, sub_hit, beat_starts[7])

    # 5. Blend Stems with Zero-Irritation Balance
    mix = (
        0.52 * pad_buf
        + 0.24 * pulse_buf
        + 0.18 * motif_buf
        + 0.35 * sfx_buf
    )
    mix = _highpass(mix, 32.0, order=2)
    peak = np.max(np.abs(mix)) + 1e-9
    mix = (mix / peak) * 0.78

    raw_wav = output_path.with_suffix(".raw.wav")
    sf.write(str(raw_wav), mix, SR, subtype="PCM_16")

    # Apply Deeper Vocal-Pocket EQ (-5.5 dB dip around 2.3kHz for crime-reporter clarity) + warm glue
    eq_cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(raw_wav),
        "-af",
        "equalizer=f=2300:width_type=q:width=0.9:g=-5.5,"
        "equalizer=f=90:width_type=q:width=1.0:g=2.2,"
        "loudnorm=I=-18:LRA=8:TP=-2.0",
        "-c:a", "libmp3lame", "-b:a", "192k",
        str(output_path),
    ]
    subprocess.run(eq_cmd, check=True)
    if raw_wav.exists():
        raw_wav.unlink()

    return output_path
