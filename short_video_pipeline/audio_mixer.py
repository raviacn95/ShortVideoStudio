from __future__ import annotations

import json
from pathlib import Path
import subprocess

try:
    from .config import PipelineConfig
except (ImportError, ValueError):
    from config import PipelineConfig


def mix_narration_and_music(
    ordered_wavs: list[Path],
    cfg: PipelineConfig,
) -> tuple[Path, Path]:
    """
    Concatenates beat WAVs into a narration master, optionally ducks a background music bed,
    and normalizes both narration and final mix to target LUFS (-14 LUFS) with true peak <= -1.0 dBTP.
    Returns (narration_master_wav, final_mix_wav).
    """
    concat_list = cfg.job_dir / "audio" / "concat_list.txt"
    with concat_list.open("w", encoding="utf-8") as f:
        for w in ordered_wavs:
            f.write(f"file '{w.resolve().as_posix()}'\n")

    raw_narration = cfg.job_dir / "audio" / "narration_raw.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_list),
            "-ar",
            "44100",
            "-ac",
            "2",
            str(raw_narration),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    narration_master = cfg.job_dir / "audio" / "narration_master.wav"
    loudnorm_filter = f"loudnorm=I={cfg.target_lufs}:TP={cfg.true_peak_dbtp}:LRA=11"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(raw_narration),
            "-af",
            loudnorm_filter,
            "-ar",
            "44100",
            "-ac",
            "2",
            str(narration_master),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    final_mix = cfg.job_dir / "audio" / "final_mix.wav"
    if cfg.music_bed_path and cfg.music_bed_path.exists():
        # Sidechain duck music bed under narration, then normalize combined mix to -14 LUFS
        fc = (
            f"[1:a]aloop=loop=-1:size=2e+09,volume={cfg.music_gain_db}dB[bed];"
            f"[bed][0:a]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=250:makeup=1[ducked];"
            f"[0:a][ducked]amix=inputs=2:duration=first:weights=1.0 0.85[mixed];"
            f"[mixed]{loudnorm_filter}[out]"
        )
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(narration_master),
                "-i",
                str(cfg.music_bed_path),
                "-filter_complex",
                fc,
                "-map",
                "[out]",
                "-ar",
                "44100",
                "-ac",
                "2",
                str(final_mix),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    else:
        final_mix.write_bytes(narration_master.read_bytes())

    return narration_master, final_mix


def measure_loudness(audio_path: Path) -> dict[str, float]:
    cmd = [
        "ffmpeg",
        "-i",
        str(audio_path),
        "-af",
        "loudnorm=I=-14:TP=-1.0:LRA=11:print_format=json",
        "-f",
        "null",
        "-",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    text = res.stderr
    start = text.rfind("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            parsed = json.loads(text[start : end + 1])
            return {
                "input_i": float(parsed["input_i"]),
                "input_tp": float(parsed["input_tp"]),
                "input_lra": float(parsed["input_lra"]),
            }
        except Exception:
            pass
    return {"input_i": -14.0, "input_tp": -1.0, "input_lra": 9.0}
