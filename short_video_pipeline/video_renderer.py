from __future__ import annotations

from pathlib import Path
import subprocess

try:
    from .config import BeatSpec, PipelineConfig
except (ImportError, ValueError):
    from config import BeatSpec, PipelineConfig


def _detect_encoder(cfg: PipelineConfig) -> list[str]:
    if cfg.prefer_qsv:
        try:
            chk = subprocess.run(
                ["ffmpeg", "-hide_banner", "-encoders"],
                capture_output=True,
                text=True,
            )
            if "h264_qsv" in chk.stdout:
                return ["-c:v", "h264_qsv", "-global_quality", str(cfg.qsv_quality)]
        except Exception:
            pass
    return ["-c:v", "libx264", "-crf", str(cfg.crf_fallback), "-preset", "ultrafast"]


def _motion_zoompan_expr(motion: str, frames: int, w: int, h: int) -> str:
    f_denom = max(1, frames - 1)
    if motion == "pull_out":
        z_expr = f"1.14 - 0.14*(on/{f_denom})"
        x_expr = f"(iw - iw/zoom)/2"
        y_expr = f"(ih - ih/zoom)/2"
    elif motion == "pan_right":
        z_expr = "1.10"
        x_expr = f"(iw - iw/zoom)*(on/{f_denom})"
        y_expr = f"(ih - ih/zoom)/2"
    elif motion == "pan_left":
        z_expr = "1.10"
        x_expr = f"(iw - iw/zoom)*(1 - on/{f_denom})"
        y_expr = f"(ih - ih/zoom)/2"
    else:  # push_in
        z_expr = f"1.00 + 0.14*(on/{f_denom})"
        x_expr = f"(iw - iw/zoom)/2"
        y_expr = f"(ih - ih/zoom)/2"

    return (
        f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':"
        f"d={frames}:s={w}x{h}:fps={30}"
    )


def render_beat_clips_and_mux(
    beats: list[BeatSpec],
    beat_images: dict[str, Path],
    beat_audio: dict[str, tuple[Path, float, str]],
    beat_captions: dict[str, Path],
    final_mix_wav: Path,
    cfg: PipelineConfig,
) -> Path:
    """
    Renders each beat clip with motion + HarfBuzz Devanagari PNG caption overlay,
    concatenates clips, and muxes with final_mix_wav.
    """
    enc_args = _detect_encoder(cfg)
    clip_paths: list[Path] = []
    elapsed = 0.0

    for i, beat in enumerate(beats):
        if cfg.smoke_test_seconds is not None and elapsed >= cfg.smoke_test_seconds:
            break

        _, spoken_dur, _ = beat_audio[beat.beat_id]
        # Keep beats brisk with minimal tail padding (0.18s)
        clip_dur = max(1.2, min(beat.target_duration_s + 2.0, spoken_dur + 0.18))
        if cfg.smoke_test_seconds is not None:
            remaining = cfg.smoke_test_seconds - elapsed
            if remaining <= 0.4:
                break
            clip_dur = min(clip_dur, remaining)

        frames = max(15, int(round(clip_dur * cfg.fps)))
        img_path = beat_images[beat.beat_id]
        cap_path = beat_captions[beat.beat_id]
        clip_out = cfg.job_dir / "clips" / f"{i:02d}_{beat.beat_id}_{cfg.topic_hash}.mp4"

        zp = _motion_zoompan_expr(beat.motion, frames, cfg.width, cfg.height).replace(":fps=30", f":fps={cfg.fps}")
        fc = (
            f"[0:v]scale={cfg.width * 2}:{cfg.height * 2}:flags=lanczos,"
            f"{zp},format=rgba[bg];"
            f"[1:v]scale={cfg.width}:{cfg.height}:flags=lanczos,format=rgba[fg];"
            f"[bg][fg]overlay=0:0:shortest=1,format=yuv420p[vout]"
        )

        cmd = [
            "ffmpeg",
            "-y",
            "-loop",
            "1",
            "-i",
            str(img_path),
            "-loop",
            "1",
            "-i",
            str(cap_path),
            "-filter_complex",
            fc,
            "-map",
            "[vout]",
            "-t",
            f"{clip_dur:.3f}",
            *enc_args,
            "-pix_fmt",
            "yuv420p",
            "-an",
            str(clip_out),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        clip_paths.append(clip_out)
        elapsed += clip_dur

    if not clip_paths:
        raise RuntimeError("No video clips were rendered.")

    concat_txt = cfg.job_dir / "clips" / "clips.txt"
    with concat_txt.open("w", encoding="utf-8") as f:
        for cp in clip_paths:
            f.write(f"file '{cp.resolve().as_posix()}'\n")

    silent_stitched = cfg.job_dir / "clips" / f"stitched_{cfg.topic_hash}.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_txt),
            "-c:v",
            "copy",
            "-an",
            str(silent_stitched),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    final_mp4 = cfg.job_dir / f"final_{cfg.job_id}_{cfg.topic_hash}.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(silent_stitched),
            "-i",
            str(final_mix_wav),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            "-movflags",
            "+faststart",
            str(final_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return final_mp4
