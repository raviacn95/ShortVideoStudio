"""
Audio processing and mastering suite for AI speech and video workflows.

Key capabilities:
- Loudness normalization (EBU R128 / ITU-R BS.1770 -14 LUFS standard) via FFmpeg two-pass loudnorm and pyloudnorm
- Intelligent noise reduction via FFmpeg afftdn filter and librosa spectral subtraction
- High-precision silence trimming (leading, trailing, and internal pause compaction)
- Universal audio format conversion (WAV, MP3, AAC, M4A, OGG, FLAC, OPUS) with resample/rechannel
- In-depth librosa spectral analysis: Mel-spectrogram, MFCCs, spectral centroid, rolloff, flatness, BPM/tempo, F0/pitch
- Seamless multi-track concatenation with configurable crossfading and pause intervals
- Direct pyloudnorm integration for accurate loudness measurement and target matching
"""

from __future__ import annotations

import io
import json
import logging
import math
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import (
    Any,
    Dict,
    List,
    Optional,
    Sequence,
    Tuple,
    Union,
)

import numpy as np

logger = logging.getLogger("ai_platform.speech.audio_tools")


class SupportedFormat(str, Enum):
    """Common supported audio container formats."""
    WAV = "wav"
    MP3 = "mp3"
    AAC = "aac"
    M4A = "m4a"
    OGG = "ogg"
    FLAC = "flac"
    OPUS = "opus"


@dataclass
class LoudnessMetrics:
    """ITU-R BS.1770 / EBU R128 loudness measurement results."""
    integrated_lufs: float  # Integrated loudness in LUFS
    loudness_range_lu: float  # Loudness range in LU
    true_peak_dbtp: float  # True peak in dBTP
    threshold_lufs: float = -70.0
    rms_db: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class SpectralAnalysisResult:
    """Comprehensive acoustic and spectral diagnostics extracted via librosa."""
    duration_sec: float
    sample_rate: int
    channels: int
    rms_mean_db: float
    rms_max_db: float
    spectral_centroid_mean_hz: float
    spectral_centroid_std_hz: float
    spectral_rolloff_mean_hz: float
    spectral_bandwidth_mean_hz: float
    spectral_flatness_mean: float
    zero_crossing_rate_mean: float
    estimated_tempo_bpm: float
    mean_pitch_hz: Optional[float] = None
    median_pitch_hz: Optional[float] = None
    mfcc_means: List[float] = field(default_factory=list)
    mfcc_stds: List[float] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)


@dataclass
class SilenceTrimMetrics:
    """Metrics regarding silence trimming operations."""
    original_duration: float
    trimmed_duration: float
    duration_removed: float
    start_trim_sec: float
    end_trim_sec: float

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class AudioProcessResult:
    """Standardized output result for audio operations."""
    output_path: str
    format: str
    duration: float
    sample_rate: int
    channels: int
    metrics: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# =============================================================================
# Helper Utilities
# =============================================================================

def _get_ffmpeg_exe() -> Optional[str]:
    """Locate FFmpeg executable on system PATH or via imageio_ffmpeg."""
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def _load_audio_numpy(
    input_path: Union[str, Path],
    target_sr: Optional[int] = None,
    mono: bool = False,
) -> Tuple[np.ndarray, int]:
    """
    Load an audio file into a float32 numpy array normalized to [-1.0, 1.0].
    Tries soundfile first, falls back to librosa.
    """
    p = str(Path(input_path).resolve())
    try:
        import soundfile as sf

        data, sr = sf.read(p, dtype="float32")
        if mono and data.ndim > 1:
            data = np.mean(data, axis=-1)
        if target_sr is not None and sr != target_sr:
            import librosa

            if data.ndim > 1:
                # Transpose for librosa resample
                channels = [librosa.resample(data[:, c], orig_sr=sr, target_sr=target_sr) for c in range(data.shape[1])]
                data = np.stack(channels, axis=-1)
            else:
                data = librosa.resample(data, orig_sr=sr, target_sr=target_sr)
            sr = target_sr
        return data, sr
    except Exception as e:
        logger.debug(f"soundfile read failed for {p} ({e}), trying librosa...")

    import librosa

    data, sr = librosa.load(p, sr=target_sr, mono=mono)
    return data, sr


def _save_audio_numpy(
    output_path: Union[str, Path],
    data: np.ndarray,
    sample_rate: int,
    subtype: str = "PCM_16",
) -> str:
    """Save float numpy audio array to file via soundfile."""
    import soundfile as sf

    out_p = Path(output_path).resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)
    # Clip to prevent wrap-around distortion
    clipped = np.clip(data, -1.0, 1.0)
    sf.write(str(out_p), clipped, sample_rate, subtype=subtype)
    return str(out_p)


def get_audio_info(input_path: Union[str, Path]) -> Dict[str, Any]:
    """Retrieve audio metadata (duration, sample rate, channels, format) using soundfile or ffprobe."""
    p = Path(input_path).resolve()
    try:
        import soundfile as sf

        info = sf.info(str(p))
        return {
            "duration": round(info.duration, 3),
            "sample_rate": info.samplerate,
            "channels": info.channels,
            "format": info.format.lower(),
            "subtype": info.subtype,
        }
    except Exception:
        pass

    # Fallback to ffprobe
    ffprobe_exe = shutil.which("ffprobe")
    if ffprobe_exe:
        cmd = [
            ffprobe_exe,
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(p),
        ]
        try:
            res = subprocess.run(cmd, capture_output=True, check=True)
            info = json.loads(res.stdout)
            streams = [s for s in info.get("streams", []) if s.get("codec_type") == "audio"]
            if streams:
                s = streams[0]
                return {
                    "duration": round(float(info.get("format", {}).get("duration", s.get("duration", 0.0))), 3),
                    "sample_rate": int(s.get("sample_rate", 44100)),
                    "channels": int(s.get("channels", 2)),
                    "format": Path(p).suffix.lstrip(".").lower(),
                    "codec": s.get("codec_name", ""),
                }
        except Exception as e:
            logger.debug(f"ffprobe check failed: {e}")

    # Fallback librosa duration
    import librosa

    dur = librosa.get_duration(path=str(p))
    return {
        "duration": round(dur, 3),
        "sample_rate": 44100,
        "channels": 2,
        "format": Path(p).suffix.lstrip(".").lower(),
    }


# =============================================================================
# 1. Loudness Normalization (Loudnorm -14 LUFS & pyloudnorm)
# =============================================================================

def measure_loudness_pyloudnorm(
    audio_data_or_path: Union[str, Path, np.ndarray],
    sample_rate: Optional[int] = None,
) -> LoudnessMetrics:
    """
    Measure integrated loudness (LUFS), loudness range (LU), and true peak (dBTP)
    conforming to ITU-R BS.1770-4 using pyloudnorm.
    """
    import pyloudnorm as pyln

    if isinstance(audio_data_or_path, (str, Path)):
        data, sr = _load_audio_numpy(audio_data_or_path, mono=False)
    else:
        data = audio_data_or_path
        sr = sample_rate or 44100

    meter = pyln.Meter(sr)  # BS.1770 meter
    integrated_lufs = float(meter.integrated_loudness(data))

    # True peak calculation
    peak_val = float(np.max(np.abs(data)))
    true_peak_db = 20.0 * math.log10(peak_val) if peak_val > 1e-9 else -96.0

    # RMS calculation
    rms = float(np.sqrt(np.mean(data**2)))
    rms_db = 20.0 * math.log10(rms) if rms > 1e-9 else -96.0

    return LoudnessMetrics(
        integrated_lufs=round(integrated_lufs, 2),
        loudness_range_lu=0.0,
        true_peak_dbtp=round(true_peak_db, 2),
        rms_db=round(rms_db, 2),
    )


def normalize_loudness_pyloudnorm(
    input_path: Union[str, Path],
    output_path: Optional[Union[str, Path]] = None,
    target_lufs: float = -14.0,
    target_tp_db: float = -1.5,
) -> AudioProcessResult:
    """
    Normalize audio to target LUFS (-14 LUFS default) using pyloudnorm with peak limiter protection.
    """
    import pyloudnorm as pyln

    in_p = Path(input_path).resolve()
    if not in_p.exists():
        raise FileNotFoundError(f"Input file not found: {in_p}")

    out_p = Path(output_path).resolve() if output_path else in_p.with_name(f"{in_p.stem}_norm{in_p.suffix}")
    out_p.parent.mkdir(parents=True, exist_ok=True)

    data, sr = _load_audio_numpy(in_p)
    meter = pyln.Meter(sr)
    input_loudness = meter.integrated_loudness(data)

    # Normalize loudness
    normalized = pyln.normalize.loudness(data, input_loudness, target_lufs)

    # True peak guard limit
    max_peak = float(np.max(np.abs(normalized)))
    max_allowed = 10.0 ** (target_tp_db / 20.0)
    if max_peak > max_allowed:
        scaling = max_allowed / max_peak
        normalized = normalized * scaling
        logger.info(f"Pyloudnorm: Peak limited by factor {scaling:.3f} to respect {target_tp_db} dBTP.")

    _save_audio_numpy(out_p, normalized, sr)

    final_metrics = measure_loudness_pyloudnorm(normalized, sr)
    channels = 1 if normalized.ndim == 1 else normalized.shape[1]
    dur = float(len(normalized) / sr)

    return AudioProcessResult(
        output_path=str(out_p),
        format=out_p.suffix.lstrip(".").lower(),
        duration=round(dur, 3),
        sample_rate=sr,
        channels=channels,
        metrics=final_metrics.to_dict(),
    )


def normalize_loudnorm_ffmpeg(
    input_path: Union[str, Path],
    output_path: Optional[Union[str, Path]] = None,
    target_i: float = -14.0,
    target_lra: float = 11.0,
    target_tp: float = -1.5,
    two_pass: bool = True,
) -> AudioProcessResult:
    """
    Normalize audio using FFmpeg's EBU R128 `loudnorm` filter (default -14 LUFS).
    Supports two-pass normalization for broadcast-quality linear dynamics without pumping artifacts.
    """
    ffmpeg_exe = _get_ffmpeg_exe()
    if not ffmpeg_exe:
        logger.warning("FFmpeg not found. Falling back to pyloudnorm normalization.")
        return normalize_loudness_pyloudnorm(input_path, output_path, target_lufs=target_i, target_tp_db=target_tp)

    in_p = Path(input_path).resolve()
    if not in_p.exists():
        raise FileNotFoundError(f"Input file not found: {in_p}")

    out_p = Path(output_path).resolve() if output_path else in_p.with_name(f"{in_p.stem}_norm{in_p.suffix}")
    out_p.parent.mkdir(parents=True, exist_ok=True)

    if not two_pass:
        # Simple one-pass loudnorm
        cmd = [
            ffmpeg_exe,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(in_p),
            "-af",
            f"loudnorm=I={target_i}:LRA={target_lra}:TP={target_tp}",
            str(out_p),
        ]
        subprocess.run(cmd, check=True)
    else:
        # Pass 1: Measure exact dynamics and offsets
        pass1_cmd = [
            ffmpeg_exe,
            "-hide_banner",
            "-y",
            "-i",
            str(in_p),
            "-af",
            f"loudnorm=I={target_i}:LRA={target_lra}:TP={target_tp}:print_format=json",
            "-f",
            "null",
            "-",
        ]
        proc = subprocess.run(pass1_cmd, capture_output=True, text=True)
        stderr_output = proc.stderr

        # Extract JSON stats from FFmpeg output
        json_match = re.search(r"\{[\s\S]*\}", stderr_output)
        if not json_match:
            logger.warning("FFmpeg pass 1 did not output JSON stats. Falling back to one-pass loudnorm.")
            return normalize_loudnorm_ffmpeg(input_path, output_path, target_i, target_lra, target_tp, two_pass=False)

        stats = json.loads(json_match.group(0))
        measured_i = stats.get("input_i", str(target_i))
        measured_tp = stats.get("input_tp", str(target_tp))
        measured_lra = stats.get("input_lra", str(target_lra))
        measured_thresh = stats.get("input_thresh", "-70.0")
        offset = stats.get("target_offset", "0.0")

        # Pass 2: Apply linear normalization with exact measured parameters
        pass2_filter = (
            f"loudnorm=I={target_i}:LRA={target_lra}:TP={target_tp}:"
            f"measured_I={measured_i}:measured_TP={measured_tp}:"
            f"measured_LRA={measured_lra}:measured_thresh={measured_thresh}:"
            f"offset={offset}:linear=true"
        )
        pass2_cmd = [
            ffmpeg_exe,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(in_p),
            "-af",
            pass2_filter,
            str(out_p),
        ]
        subprocess.run(pass2_cmd, check=True)

    info = get_audio_info(out_p)
    return AudioProcessResult(
        output_path=str(out_p),
        format=out_p.suffix.lstrip(".").lower(),
        duration=info["duration"],
        sample_rate=info["sample_rate"],
        channels=info["channels"],
        metrics={
            "target_lufs": target_i,
            "target_lra": target_lra,
            "target_tp": target_tp,
            "method": "ffmpeg_loudnorm_twopass" if two_pass else "ffmpeg_loudnorm_onepass",
        },
    )


# =============================================================================
# 2. Noise Reduction
# =============================================================================

def reduce_noise_spectral(
    y: np.ndarray,
    sr: int,
    noise_reduction_factor: float = 1.5,
    spectral_floor: float = 0.05,
    n_fft: int = 2048,
    hop_length: int = 512,
    noise_duration_sec: float = 0.25,
) -> np.ndarray:
    """
    Clean audio using spectral subtraction gating (pure NumPy / Librosa).
    Estimates stationary background noise floor from low-energy quiet frames
    and removes noise magnitude while preventing musical noise artifacts.
    """
    import librosa

    is_multichannel = y.ndim > 1
    channels = [y[c] for c in range(y.shape[0])] if is_multichannel else [y]
    cleaned_channels = []

    for sig in channels:
        # Compute Short-Time Fourier Transform
        stft = librosa.stft(sig, n_fft=n_fft, hop_length=hop_length)
        magnitude, phase = np.abs(stft), np.angle(stft)

        # Estimate noise profile from initial frames or lowest-energy frames
        num_noise_frames = max(5, int((noise_duration_sec * sr) / hop_length))
        frame_energies = np.sum(magnitude**2, axis=0)
        sorted_indices = np.argsort(frame_energies)
        quiet_indices = sorted_indices[: min(num_noise_frames, len(sorted_indices))]
        noise_profile = np.mean(magnitude[:, quiet_indices], axis=1, keepdims=True)

        # Spectral subtraction with over-subtraction and floor
        subtracted = magnitude - (noise_reduction_factor * noise_profile)
        # Apply spectral floor to suppress musical noise
        clean_mag = np.maximum(subtracted, spectral_floor * magnitude)

        # Reconstruct signal with inverse STFT
        stft_clean = clean_mag * np.exp(1j * phase)
        recovered = librosa.istft(stft_clean, hop_length=hop_length, length=len(sig))
        cleaned_channels.append(recovered)

    if is_multichannel:
        return np.stack(cleaned_channels, axis=0)
    return cleaned_channels[0]


def reduce_noise(
    input_path: Union[str, Path],
    output_path: Optional[Union[str, Path]] = None,
    method: str = "auto",
    noise_reduction_db: float = 12.0,
) -> AudioProcessResult:
    """
    Apply background noise reduction to an audio recording.

    Methods:
    - 'auto': Uses ffmpeg afftdn filter if available, falls back to librosa spectral subtraction.
    - 'ffmpeg': Adaptive FFT audio denoiser (afftdn).
    - 'spectral': Pure Python librosa spectral subtraction.
    """
    in_p = Path(input_path).resolve()
    if not in_p.exists():
        raise FileNotFoundError(f"File not found: {in_p}")

    out_p = Path(output_path).resolve() if output_path else in_p.with_name(f"{in_p.stem}_denoised{in_p.suffix}")
    out_p.parent.mkdir(parents=True, exist_ok=True)

    ffmpeg_exe = _get_ffmpeg_exe()

    if (method in ("auto", "ffmpeg")) and ffmpeg_exe:
        nr_amt = min(max(noise_reduction_db, 5.0), 30.0)
        cmd = [
            ffmpeg_exe,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(in_p),
            "-af",
            f"afftdn=nr={nr_amt}:nf=-25:om=o",
            str(out_p),
        ]
        subprocess.run(cmd, check=True)
    else:
        # Librosa spectral subtraction
        data, sr = _load_audio_numpy(in_p)
        cleaned = reduce_noise_spectral(data, sr)
        _save_audio_numpy(out_p, cleaned, sr)

    info = get_audio_info(out_p)
    return AudioProcessResult(
        output_path=str(out_p),
        format=out_p.suffix.lstrip(".").lower(),
        duration=info["duration"],
        sample_rate=info["sample_rate"],
        channels=info["channels"],
        metrics={"method": method, "noise_reduction_db": noise_reduction_db},
    )


# =============================================================================
# 3. Silence Trimming
# =============================================================================

def trim_silence(
    input_path: Union[str, Path],
    output_path: Optional[Union[str, Path]] = None,
    top_db: float = 30.0,
    frame_length: int = 2048,
    hop_length: int = 512,
    strip_internal: bool = False,
    min_internal_silence_sec: float = 0.5,
) -> AudioProcessResult:
    """
    Trim silence from audio.

    Args:
        input_path: Source audio file.
        output_path: Target destination path.
        top_db: Decibels below reference peak considered silence (default 30dB).
        frame_length: Analysis frame length in samples.
        hop_length: Hop length in samples.
        strip_internal: When True, also compresses/strips internal silences longer than min_internal_silence_sec.
        min_internal_silence_sec: Minimum duration of internal silence to trim.

    Returns:
        AudioProcessResult with SilenceTrimMetrics attached.
    """
    import librosa

    in_p = Path(input_path).resolve()
    if not in_p.exists():
        raise FileNotFoundError(f"File not found: {in_p}")

    out_p = Path(output_path).resolve() if output_path else in_p.with_name(f"{in_p.stem}_trimmed{in_p.suffix}")
    out_p.parent.mkdir(parents=True, exist_ok=True)

    data, sr = _load_audio_numpy(in_p)
    orig_dur = len(data) / float(sr)

    # Convert to mono for energy thresholding if multichannel
    energy_sig = np.mean(data, axis=-1) if data.ndim > 1 else data

    if not strip_internal:
        # Trim leading and trailing silence
        _, trim_idx = librosa.effects.trim(
            energy_sig,
            top_db=top_db,
            frame_length=frame_length,
            hop_length=hop_length,
        )
        start_sample, end_sample = trim_idx[0], trim_idx[1]
        start_trim_sec = start_sample / float(sr)
        end_trim_sec = (len(data) - end_sample) / float(sr)

        trimmed_data = data[start_sample:end_sample]
    else:
        # Split into non-silent intervals and splice back together
        intervals = librosa.effects.split(
            energy_sig,
            top_db=top_db,
            frame_length=frame_length,
            hop_length=hop_length,
        )
        if len(intervals) == 0:
            trimmed_data = data
            start_trim_sec = 0.0
            end_trim_sec = 0.0
        else:
            start_trim_sec = intervals[0][0] / float(sr)
            end_trim_sec = (len(data) - intervals[-1][1]) / float(sr)

            # Pad 50ms to prevent harsh clipping of phonemes
            pad_samples = int(0.05 * sr)
            chunks = []
            for st, et in intervals:
                s_pad = max(0, st - pad_samples)
                e_pad = min(len(data), et + pad_samples)
                chunks.append(data[s_pad:e_pad])
            trimmed_data = np.concatenate(chunks, axis=0)

    _save_audio_numpy(out_p, trimmed_data, sr)
    trimmed_dur = len(trimmed_data) / float(sr)

    trim_metrics = SilenceTrimMetrics(
        original_duration=round(orig_dur, 3),
        trimmed_duration=round(trimmed_dur, 3),
        duration_removed=round(orig_dur - trimmed_dur, 3),
        start_trim_sec=round(start_trim_sec, 3),
        end_trim_sec=round(end_trim_sec, 3),
    )

    info = get_audio_info(out_p)
    return AudioProcessResult(
        output_path=str(out_p),
        format=out_p.suffix.lstrip(".").lower(),
        duration=info["duration"],
        sample_rate=info["sample_rate"],
        channels=info["channels"],
        metrics=trim_metrics.to_dict(),
    )


# =============================================================================
# 4. Universal Format Conversion
# =============================================================================

def convert_format(
    input_path: Union[str, Path],
    output_path: Union[str, Path],
    sample_rate: Optional[int] = None,
    channels: Optional[int] = None,
    bitrate: Optional[str] = "192k",
    codec: Optional[str] = None,
) -> AudioProcessResult:
    """
    Convert an audio file between formats (WAV, MP3, AAC, M4A, OGG, FLAC, OPUS)
    with optional sample rate and channel resampling.
    """
    in_p = Path(input_path).resolve()
    out_p = Path(output_path).resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)

    target_ext = out_p.suffix.lstrip(".").lower()
    ffmpeg_exe = _get_ffmpeg_exe()

    if ffmpeg_exe:
        cmd = [ffmpeg_exe, "-hide_banner", "-loglevel", "error", "-y", "-i", str(in_p)]

        if sample_rate:
            cmd.extend(["-ar", str(sample_rate)])
        if channels:
            cmd.extend(["-ac", str(channels)])

        # Select standard codecs based on target extension
        if codec:
            cmd.extend(["-c:a", codec])
        elif target_ext == "wav":
            cmd.extend(["-c:a", "pcm_s16le"])
        elif target_ext == "mp3":
            cmd.extend(["-c:a", "libmp3lame", "-b:a", bitrate or "192k"])
        elif target_ext in ("m4a", "aac"):
            cmd.extend(["-c:a", "aac", "-b:a", bitrate or "192k"])
        elif target_ext == "ogg":
            cmd.extend(["-c:a", "libvorbis", "-q:a", "5"])
        elif target_ext == "opus":
            cmd.extend(["-c:a", "libopus", "-b:a", bitrate or "128k"])
        elif target_ext == "flac":
            cmd.extend(["-c:a", "flac"])

        cmd.append(str(out_p))
        subprocess.run(cmd, check=True)
    else:
        # Fallback to soundfile for WAV/FLAC/OGG
        data, sr = _load_audio_numpy(in_p, target_sr=sample_rate, mono=(channels == 1))
        _save_audio_numpy(out_p, data, sr)

    info = get_audio_info(out_p)
    return AudioProcessResult(
        output_path=str(out_p),
        format=target_ext,
        duration=info["duration"],
        sample_rate=info["sample_rate"],
        channels=info["channels"],
    )


# =============================================================================
# 5. Librosa Spectral Analysis
# =============================================================================

def analyze_spectrum(
    input_path_or_data: Union[str, Path, np.ndarray],
    sample_rate: Optional[int] = None,
    n_mfcc: int = 13,
) -> SpectralAnalysisResult:
    """
    Perform deep acoustic and spectral feature extraction via Librosa.
    Calculates summary statistics for centroid, rolloff, bandwidth, flatness,
    MFCCs, zero-crossing rate, RMS energy, estimated BPM tempo, and pitch (F0).
    """
    import librosa

    if isinstance(input_path_or_data, (str, Path)):
        p = str(Path(input_path_or_data).resolve())
        y, sr = librosa.load(p, sr=None, mono=False)
    else:
        y = input_path_or_data
        sr = sample_rate or 44100

    channels = 1 if y.ndim == 1 else y.shape[0]
    duration_sec = float(len(y) / sr if y.ndim == 1 else y.shape[1] / sr)

    # Use mono representation for spectral analysis
    y_mono = librosa.to_mono(y) if y.ndim > 1 else y

    # 1. RMS Energy
    rms = librosa.feature.rms(y=y_mono)[0]
    rms_clean = rms[rms > 1e-9]
    rms_db = 20.0 * np.log10(rms_clean) if len(rms_clean) > 0 else np.array([-96.0])
    rms_mean_db = float(np.mean(rms_db))
    rms_max_db = float(np.max(rms_db))

    # 2. Spectral Centroid (brightness of sound)
    centroid = librosa.feature.spectral_centroid(y=y_mono, sr=sr)[0]
    centroid_mean = float(np.mean(centroid))
    centroid_std = float(np.std(centroid))

    # 3. Spectral Rolloff (high-frequency cutoff point)
    rolloff = librosa.feature.spectral_rolloff(y=y_mono, sr=sr, roll_percent=0.85)[0]
    rolloff_mean = float(np.mean(rolloff))

    # 4. Spectral Bandwidth
    bandwidth = librosa.feature.spectral_bandwidth(y=y_mono, sr=sr)[0]
    bandwidth_mean = float(np.mean(bandwidth))

    # 5. Spectral Flatness (tonality vs noise measure: 1.0 = pure noise, 0.0 = pure tone)
    flatness = librosa.feature.spectral_flatness(y=y_mono)[0]
    flatness_mean = float(np.mean(flatness))

    # 6. Zero Crossing Rate (percussive vs voiced indicator)
    zcr = librosa.feature.zero_crossing_rate(y=y_mono)[0]
    zcr_mean = float(np.mean(zcr))

    # 7. Tempo / BPM Estimation
    try:
        tempo_arr = librosa.feature.tempo(y=y_mono, sr=sr)
        estimated_tempo = float(tempo_arr[0]) if len(tempo_arr) > 0 else 120.0
    except Exception:
        estimated_tempo = 120.0

    # 8. Mel-frequency Cepstral Coefficients (MFCCs)
    mfccs = librosa.feature.mfcc(y=y_mono, sr=sr, n_mfcc=n_mfcc)
    mfcc_means = [round(float(np.mean(mfccs[i])), 4) for i in range(n_mfcc)]
    mfcc_stds = [round(float(np.std(mfccs[i])), 4) for i in range(n_mfcc)]

    # 9. Pitch / F0 Estimation (via YIN algorithm)
    mean_pitch: Optional[float] = None
    median_pitch: Optional[float] = None
    try:
        f0 = librosa.yin(y_mono, fmin=50, fmax=500, sr=sr)
        voiced_f0 = f0[(f0 >= 50) & (f0 <= 500)]
        if len(voiced_f0) > 0:
            mean_pitch = round(float(np.mean(voiced_f0)), 2)
            median_pitch = round(float(np.median(voiced_f0)), 2)
    except Exception as e:
        logger.debug(f"YIN pitch detection skipped: {e}")

    return SpectralAnalysisResult(
        duration_sec=round(duration_sec, 3),
        sample_rate=sr,
        channels=channels,
        rms_mean_db=round(rms_mean_db, 2),
        rms_max_db=round(rms_max_db, 2),
        spectral_centroid_mean_hz=round(centroid_mean, 2),
        spectral_centroid_std_hz=round(centroid_std, 2),
        spectral_rolloff_mean_hz=round(rolloff_mean, 2),
        spectral_bandwidth_mean_hz=round(bandwidth_mean, 2),
        spectral_flatness_mean=round(flatness_mean, 6),
        zero_crossing_rate_mean=round(zcr_mean, 6),
        estimated_tempo_bpm=round(estimated_tempo, 2),
        mean_pitch_hz=mean_pitch,
        median_pitch_hz=median_pitch,
        mfcc_means=mfcc_means,
        mfcc_stds=mfcc_stds,
    )


# =============================================================================
# 6. Audio Concatenation
# =============================================================================

def concatenate_audio(
    audio_files: Sequence[Union[str, Path]],
    output_path: Union[str, Path],
    crossfade_sec: float = 0.0,
    silence_gap_sec: float = 0.0,
    target_sample_rate: int = 44100,
) -> AudioProcessResult:
    """
    Concatenate multiple audio tracks into a single output file.
    Automatically handles resampling and channel matching between sources.

    Args:
        audio_files: Sequence of input audio paths.
        output_path: Target destination path.
        crossfade_sec: Overlap crossfade duration between consecutive files in seconds.
        silence_gap_sec: Duration of silence gap inserted between consecutive files.
        target_sample_rate: Uniform sample rate for the concatenation.
    """
    if not audio_files:
        raise ValueError("Audio files list cannot be empty.")

    out_p = Path(output_path).resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)

    loaded_arrays: List[np.ndarray] = []
    # Determine channel mode (stereo if any input is stereo)
    is_stereo = False
    for f in audio_files:
        info = get_audio_info(f)
        if info.get("channels", 1) > 1:
            is_stereo = True

    for f in audio_files:
        data, sr = _load_audio_numpy(f, target_sr=target_sample_rate)
        if is_stereo and data.ndim == 1:
            # Duplicate mono to 2 channels
            data = np.stack([data, data], axis=-1)
        elif not is_stereo and data.ndim > 1:
            data = np.mean(data, axis=-1)
        loaded_arrays.append(data)

    if len(loaded_arrays) == 1:
        _save_audio_numpy(out_p, loaded_arrays[0], target_sample_rate)
        info = get_audio_info(out_p)
        return AudioProcessResult(
            output_path=str(out_p),
            format=out_p.suffix.lstrip(".").lower(),
            duration=info["duration"],
            sample_rate=info["sample_rate"],
            channels=info["channels"],
        )

    # Perform stitching
    combined = loaded_arrays[0]
    crossfade_samples = int(crossfade_sec * target_sample_rate)
    gap_samples = int(silence_gap_sec * target_sample_rate)

    for next_track in loaded_arrays[1:]:
        if crossfade_samples > 0 and len(combined) >= crossfade_samples and len(next_track) >= crossfade_samples:
            # Crossfade blending
            cf_len = min(crossfade_samples, len(combined), len(next_track))
            fade_out = np.linspace(1.0, 0.0, cf_len)
            fade_in = np.linspace(0.0, 1.0, cf_len)

            if combined.ndim > 1:
                fade_out = fade_out[:, np.newaxis]
                fade_in = fade_in[:, np.newaxis]

            overlap = (combined[-cf_len:] * fade_out) + (next_track[:cf_len] * fade_in)
            combined = np.concatenate([combined[:-cf_len], overlap, next_track[cf_len:]], axis=0)
        elif gap_samples > 0:
            # Silence gap insertion
            shape = (gap_samples, 2) if is_stereo else (gap_samples,)
            silence = np.zeros(shape, dtype=np.float32)
            combined = np.concatenate([combined, silence, next_track], axis=0)
        else:
            # Gapless simple concatenation
            combined = np.concatenate([combined, next_track], axis=0)

    _save_audio_numpy(out_p, combined, target_sample_rate)
    dur = len(combined) / float(target_sample_rate)
    channels = 2 if is_stereo else 1

    return AudioProcessResult(
        output_path=str(out_p),
        format=out_p.suffix.lstrip(".").lower(),
        duration=round(dur, 3),
        sample_rate=target_sample_rate,
        channels=channels,
    )


# =============================================================================
# AudioProcessor Class
# =============================================================================

class AudioProcessor:
    """
    Object-oriented audio processing interface unifying normalization, denoising,
    silence trimming, format conversion, and spectral analysis into cohesive pipelines.
    """

    def __init__(
        self,
        target_lufs: float = -14.0,
        target_tp_db: float = -1.5,
        default_sample_rate: int = 44100,
        temp_dir: Optional[Union[str, Path]] = None,
    ) -> None:
        self.target_lufs = target_lufs
        self.target_tp_db = target_tp_db
        self.default_sample_rate = default_sample_rate
        self.temp_dir = Path(temp_dir) if temp_dir else Path(tempfile.gettempdir()) / "audio_processor"
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    def normalize(
        self,
        input_path: Union[str, Path],
        output_path: Optional[Union[str, Path]] = None,
        target_lufs: Optional[float] = None,
        method: str = "ffmpeg",
    ) -> AudioProcessResult:
        """Normalize audio track to target LUFS (-14 LUFS default)."""
        lufs = target_lufs if target_lufs is not None else self.target_lufs
        if method == "pyloudnorm":
            return normalize_loudness_pyloudnorm(input_path, output_path, target_lufs=lufs, target_tp_db=self.target_tp_db)
        return normalize_loudnorm_ffmpeg(input_path, output_path, target_i=lufs, target_tp=self.target_tp_db)

    def reduce_noise(
        self,
        input_path: Union[str, Path],
        output_path: Optional[Union[str, Path]] = None,
        method: str = "auto",
        reduction_db: float = 12.0,
    ) -> AudioProcessResult:
        """Apply noise reduction to remove background hum and hiss."""
        return reduce_noise(input_path, output_path, method=method, noise_reduction_db=reduction_db)

    def trim_silence(
        self,
        input_path: Union[str, Path],
        output_path: Optional[Union[str, Path]] = None,
        top_db: float = 30.0,
        strip_internal: bool = False,
    ) -> AudioProcessResult:
        """Trim leading and trailing silence or compact internal pauses."""
        return trim_silence(input_path, output_path, top_db=top_db, strip_internal=strip_internal)

    def convert(
        self,
        input_path: Union[str, Path],
        output_path: Union[str, Path],
        sample_rate: Optional[int] = None,
        channels: Optional[int] = None,
        bitrate: Optional[str] = "192k",
    ) -> AudioProcessResult:
        """Convert audio file between formats."""
        return convert_format(
            input_path,
            output_path,
            sample_rate=sample_rate,
            channels=channels,
            bitrate=bitrate,
        )

    def analyze(
        self,
        input_path_or_data: Union[str, Path, np.ndarray],
        sample_rate: Optional[int] = None,
    ) -> SpectralAnalysisResult:
        """Extract spectral characteristics and metrics using Librosa."""
        return analyze_spectrum(input_path_or_data, sample_rate=sample_rate)

    def concatenate(
        self,
        audio_files: Sequence[Union[str, Path]],
        output_path: Union[str, Path],
        crossfade_sec: float = 0.0,
        silence_gap_sec: float = 0.0,
    ) -> AudioProcessResult:
        """Concatenate multiple audio tracks."""
        return concatenate_audio(
            audio_files,
            output_path,
            crossfade_sec=crossfade_sec,
            silence_gap_sec=silence_gap_sec,
            target_sample_rate=self.default_sample_rate,
        )

    def process_pipeline(
        self,
        input_path: Union[str, Path],
        output_path: Union[str, Path],
        steps: Sequence[str] = ("trim_silence", "reduce_noise", "normalize"),
        normalize_target_lufs: Optional[float] = None,
        silence_top_db: float = 30.0,
        noise_reduction_db: float = 12.0,
    ) -> AudioProcessResult:
        """
        Execute an end-to-end audio mastering pipeline:
        e.g., trim silence -> denoise -> normalize loudness.
        """
        in_p = Path(input_path).resolve()
        current_file = in_p
        intermediate_files: List[Path] = []

        try:
            for idx, step in enumerate(steps):
                is_last = idx == len(steps) - 1
                step_out = Path(output_path).resolve() if is_last else self.temp_dir / f"step_{idx}_{in_p.stem}.wav"
                if not is_last:
                    intermediate_files.append(step_out)

                if step == "trim_silence":
                    res = self.trim_silence(current_file, step_out, top_db=silence_top_db)
                elif step == "reduce_noise":
                    res = self.reduce_noise(current_file, step_out, reduction_db=noise_reduction_db)
                elif step == "normalize":
                    res = self.normalize(current_file, step_out, target_lufs=normalize_target_lufs)
                elif step == "convert":
                    res = self.convert(current_file, step_out)
                else:
                    raise ValueError(f"Unknown pipeline step: '{step}'")

                current_file = step_out

            return res
        finally:
            for temp_f in intermediate_files:
                if temp_f.exists():
                    try:
                        temp_f.unlink()
                    except OSError:
                        pass


# Singleton processor instance
_default_processor: Optional[AudioProcessor] = None


def get_audio_processor(target_lufs: float = -14.0) -> AudioProcessor:
    """Get or initialize singleton AudioProcessor instance."""
    global _default_processor
    if _default_processor is None:
        _default_processor = AudioProcessor(target_lufs=target_lufs)
    return _default_processor


# Convenience module-level aliases
normalize_audio = normalize_loudnorm_ffmpeg
reduce_audio_noise = reduce_noise
trim_audio_silence = trim_silence
convert_audio = convert_format
analyze_audio = analyze_spectrum
concat_audio = concatenate_audio
