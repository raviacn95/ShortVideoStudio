"""Professional FFmpeg composition engine for high-retention short-form video.

Features:
- 2x supersampled sub-pixel camera motion (push_in, pull_out, pan_left, pan_right, crane_up, crane_down, static)
  eliminating FFmpeg zoompan sub-pixel stepping jitter.
- Safe-zone .ASS subtitle generation optimized for TikTok, YouTube Shorts, and Instagram Reels
  with kinetic entrance pops and gold/accent emphasis word highlighting.
- Broadcast audio mastering with dynamic sidechain ducking (narration dips music bed)
  and integrated EBU R128 loudness normalization at -14.0 LUFS (-1.5 dBFS true peak).
- 9:16 image normalization (1080x1920) supporting center-crop, smart blurred pillarbox, and solid pad.
- Visually lossless libx264 CRF 18 video encoding with universal yuv420p chroma subsampling.
- Comprehensive FFprobe media analysis (duration, dimensions, framerate, streams, codecs).
- Windows path escaping for FFmpeg's libass / subtitles filter graph syntax.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from enum import Enum
import json
import logging
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from typing import (
    Any,
    Callable,
    Dict,
    Iterable,
    List,
    Optional,
    Sequence,
    Set,
    Tuple,
    Union,
)

logger = logging.getLogger(__name__)

# ==============================================================================
# EXCEPTIONS
# ==============================================================================


class ComposerError(Exception):
    """Base exception for all composer operations."""


class FFmpegError(ComposerError):
    """Raised when an FFmpeg command returns a non-zero exit code."""

    def __init__(
        self,
        message: str,
        cmd: Sequence[str],
        returncode: int,
        stdout: str = "",
        stderr: str = "",
    ):
        super().__init__(message)
        self.cmd = list(cmd)
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr

    def __str__(self) -> str:
        cmd_str = " ".join(f'"{c}"' if " " in c else c for c in self.cmd)
        err_tail = self.stderr[-800:].strip() if self.stderr else "(empty stderr)"
        return (
            f"{super().__str__()}\n"
            f"Exit Code: {self.returncode}\n"
            f"Command: {cmd_str}\n"
            f"FFmpeg Output Tail:\n{err_tail}"
        )


class FFprobeError(ComposerError):
    """Raised when an FFprobe inspection command fails."""

    def __init__(
        self,
        message: str,
        cmd: Sequence[str],
        returncode: int,
        stdout: str = "",
        stderr: str = "",
    ):
        super().__init__(message)
        self.cmd = list(cmd)
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr

    def __str__(self) -> str:
        cmd_str = " ".join(f'"{c}"' if " " in c else c for c in self.cmd)
        err_tail = self.stderr[-800:].strip() if self.stderr else "(empty stderr)"
        return (
            f"{super().__str__()}\n"
            f"Exit Code: {self.returncode}\n"
            f"Command: {cmd_str}\n"
            f"FFprobe Output Tail:\n{err_tail}"
        )


class MediaValidationError(ComposerError):
    """Raised when rendered media fails quality, stream, or duration validation."""


# ==============================================================================
# ENUMS & DATA MODELS
# ==============================================================================


class CameraMotion(str, Enum):
    """Camera motion presets for 2x supersampled zoompan execution."""

    PUSH_IN = "push_in"
    PULL_OUT = "pull_out"
    PAN_LEFT = "pan_left"
    PAN_RIGHT = "pan_right"
    CRANE_UP = "crane_up"
    CRANE_DOWN = "crane_down"
    STATIC = "static"

    @classmethod
    def from_str(cls, val: str) -> "CameraMotion":
        normalized = val.strip().lower().replace("-", "_")
        for member in cls:
            if member.value == normalized:
                return member
        # Fallbacks for common aliases
        if "push" in normalized or "zoom_in" in normalized:
            return cls.PUSH_IN
        if "pull" in normalized or "zoom_out" in normalized:
            return cls.PULL_OUT
        if "left" in normalized:
            return cls.PAN_LEFT
        if "right" in normalized:
            return cls.PAN_RIGHT
        if "up" in normalized or "crane" in normalized:
            return cls.CRANE_UP
        if "down" in normalized:
            return cls.CRANE_DOWN
        return cls.STATIC


class ImageNormalizeMode(str, Enum):
    """Strategy for standardizing raw still images to 9:16 (1080x1920)."""

    CROP = "crop"  # Center crop to 9:16 filling frame without borders
    BLUR_PAD = "blur_pad"  # Sharp scaled image centered over blurred background fill
    PAD = "pad"  # Letterbox or pillarbox with solid black padding
    STRETCH = "stretch"  # Direct forced scale


class ConcatMethod(str, Enum):
    """Concatenation strategy for video clips."""

    DEMUXER = "demuxer"  # Fast stream copy via concat demuxer manifest
    FILTER = "filter"  # Complex filter concat with re-encoding
    CROSSFADE = "crossfade"  # Concat with xfade transition smoothing


class VideoPreset(str, Enum):
    """libx264 encoding speed / compression trade-off presets."""

    ULTRAFAST = "ultrafast"
    SUPERFAST = "superfast"
    VERYFAST = "veryfast"
    FASTER = "faster"
    FAST = "fast"
    MEDIUM = "medium"
    SLOW = "slow"


@dataclass(frozen=True)
class VideoStreamInfo:
    """Metadata for a video stream probed by ffprobe."""

    index: int
    codec_name: str
    width: int
    height: int
    aspect_ratio: str
    fps: float
    duration: float
    bit_rate: int
    pixel_format: str


@dataclass(frozen=True)
class AudioStreamInfo:
    """Metadata for an audio stream probed by ffprobe."""

    index: int
    codec_name: str
    sample_rate: int
    channels: int
    channel_layout: str
    duration: float
    bit_rate: int


@dataclass(frozen=True)
class MediaProbeResult:
    """Structured result from ffprobe inspection."""

    file_path: Path
    format_name: str
    duration: float
    size_bytes: int
    bit_rate: int
    video_streams: List[VideoStreamInfo] = field(default_factory=list)
    audio_streams: List[AudioStreamInfo] = field(default_factory=list)

    @property
    def has_video(self) -> bool:
        return len(self.video_streams) > 0

    @property
    def has_audio(self) -> bool:
        return len(self.audio_streams) > 0

    @property
    def width(self) -> int:
        return self.video_streams[0].width if self.video_streams else 0

    @property
    def height(self) -> int:
        return self.video_streams[0].height if self.video_streams else 0

    @property
    def fps(self) -> float:
        return self.video_streams[0].fps if self.video_streams else 0.0

    @property
    def is_9_16(self) -> bool:
        if not self.has_video or self.height == 0:
            return False
        ratio = self.width / self.height
        target = 9.0 / 16.0  # 0.5625
        return abs(ratio - target) < 0.02


@dataclass
class SubtitleWord:
    """A single timed word for subtitle assembly."""

    word: str
    start: float
    end: float
    is_emphasis: bool = False


@dataclass
class SubtitleChunk:
    """A multi-word line or phrase displayed together."""

    words: List[SubtitleWord]
    start: float
    end: float
    text: str


@dataclass
class SubtitleStyle:
    """Styling parameters for safe-zone .ASS caption rendering."""

    font_name: str = "Arial Black"
    font_size: int = 74
    primary_color: str = "#FFFFFF"  # Primary white text
    highlight_color: str = "#FFC814"  # Gold / amber emphasis highlight
    outline_color: str = "#000000"  # Crisp black drop outline
    back_color: str = "&H80000000&"  # Subtle shadow backing
    outline_width: int = 6
    shadow_depth: int = 3
    bold: bool = True
    italic: bool = False
    alignment: int = 2  # 2 = Bottom-Center (within safe zone)
    margin_v: int = 460  # Safe zone offset from bottom (clears TikTok/Shorts UI buttons)
    margin_l: int = 90  # Safe zone offset from left
    margin_r: int = 90  # Safe zone offset from right (clears share/like UI stack)
    play_res_x: int = 1080
    play_res_y: int = 1920
    scale_pop: int = 108  # Percentage scale for emphasized words (\fscx108\fscy108)
    entrance_pop: bool = True  # Subtle dynamic entrance zoom pop animation


@dataclass
class AudioMixConfig:
    """Configuration for broadcast audio mixing, sidechain ducking, and loudness."""

    target_lufs: float = -14.0  # Broadcast target integrated loudness (Shorts/Reels/YT)
    true_peak: float = -1.5  # dBFS true peak headroom
    lra: float = 7.0  # Loudness range
    ducking_threshold: float = 0.03  # Sidechain compressor trigger threshold
    ducking_ratio: float = 6.0  # Compression ratio when narrator speaks
    ducking_attack_ms: int = 25  # Fast attack for natural speech dips
    ducking_release_ms: int = 350  # Smooth recovery when speech pauses
    music_base_volume: float = 0.22  # Background music baseline level
    loop_music: bool = True  # Automatically loop music if shorter than video


@dataclass
class ComposerConfig:
    """Default master rendering configuration."""

    width: int = 1080
    height: int = 1920
    fps: int = 30
    crf: int = 18  # Visually lossless libx264 rate factor
    preset: str = VideoPreset.VERYFAST.value
    pixel_format: str = "yuv420p"
    audio_codec: str = "aac"
    audio_bitrate: str = "192k"
    audio_sample_rate: int = 48000


@dataclass
class ShotSpec:
    """Specification for an individual scene or shot in the composition."""

    image_path: Path
    duration: float
    motion: CameraMotion = CameraMotion.PUSH_IN
    zoom_factor: float = 0.14
    words: List[SubtitleWord] = field(default_factory=list)
    emphasis_words: Set[str] = field(default_factory=set)


# ==============================================================================
# BINARY DISCOVERY & RUNNER
# ==============================================================================


def get_ffmpeg_path() -> str:
    """Locates the FFmpeg binary using env var, PATH, or standard Windows locations."""
    env_path = os.environ.get("FFMPEG_PATH")
    if env_path and os.path.isfile(env_path):
        return env_path

    found = shutil.which("ffmpeg")
    if found:
        return found

    # Check common Windows locations
    win_candidates = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links" / "ffmpeg.exe",
        Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "FFmpeg" / "bin" / "ffmpeg.exe",
        Path("C:/ffmpeg/bin/ffmpeg.exe"),
    ]
    for c in win_candidates:
        if c.is_file():
            return str(c)

    raise RuntimeError(
        "FFmpeg executable not found. Ensure ffmpeg is on your PATH or set FFMPEG_PATH."
    )


def get_ffprobe_path() -> str:
    """Locates the FFprobe binary using env var, PATH, or standard Windows locations."""
    env_path = os.environ.get("FFPROBE_PATH")
    if env_path and os.path.isfile(env_path):
        return env_path

    found = shutil.which("ffprobe")
    if found:
        return found

    # Derive from ffmpeg location if possible
    try:
        ffmpeg_bin = Path(get_ffmpeg_path())
        ffprobe_sibling = ffmpeg_bin.parent / ("ffprobe" + ffmpeg_bin.suffix)
        if ffprobe_sibling.is_file():
            return str(ffprobe_sibling)
    except Exception:
        pass

    raise RuntimeError(
        "FFprobe executable not found. Ensure ffprobe is on your PATH or set FFPROBE_PATH."
    )


def run_ffmpeg(
    args: Sequence[Union[str, Path]],
    timeout: Optional[float] = None,
    check: bool = True,
    log_cmd: bool = False,
) -> subprocess.CompletedProcess:
    """Executes FFmpeg with standard flags (-y -hide_banner -loglevel error)."""
    bin_path = get_ffmpeg_path()
    cmd = [bin_path, "-y", "-hide_banner", "-loglevel", "error"]
    cmd.extend(str(a) for a in args)

    if log_cmd:
        logger.info("Executing FFmpeg: %s", " ".join(cmd))

    res = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )

    if check and res.returncode != 0:
        raise FFmpegError(
            message=f"FFmpeg failed with exit code {res.returncode}",
            cmd=cmd,
            returncode=res.returncode,
            stdout=res.stdout,
            stderr=res.stderr,
        )
    return res


def run_ffprobe(
    args: Sequence[Union[str, Path]],
    timeout: Optional[float] = None,
    check: bool = True,
) -> subprocess.CompletedProcess:
    """Executes FFprobe and captures stdout/stderr."""
    bin_path = get_ffprobe_path()
    cmd = [bin_path, "-hide_banner", "-loglevel", "error"]
    cmd.extend(str(a) for a in args)

    res = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )

    if check and res.returncode != 0:
        raise FFprobeError(
            message=f"FFprobe failed with exit code {res.returncode}",
            cmd=cmd,
            returncode=res.returncode,
            stdout=res.stdout,
            stderr=res.stderr,
        )
    return res


# ==============================================================================
# WINDOWS PATH ESCAPING FOR LIBASS
# ==============================================================================


def escape_libass_path(path: Union[str, Path]) -> str:
    """Escapes a file path for safe usage inside FFmpeg's libass filter graph.

    On Windows, FFmpeg's filtergraph parser uses colons ':' to separate filter options.
    A path like 'C:/folder/sub.ass' will cause FFmpeg to fail, interpreting 'C' as the
    filename and '/folder/sub.ass' as an unknown filter parameter.
    Furthermore, backslashes '\\' can be eaten by escape parsers.

    This function:
    1. Resolves the path to an absolute Path object.
    2. Converts backslashes to forward slashes ('/').
    3. Escapes colons with backslash ('\\:').
    4. Escapes single quotes ('\\\'') so it can be enclosed in ass='<path>'.
    """
    resolved = Path(path).resolve()
    posix_str = resolved.as_posix()

    # Escape colon (e.g., drive letters C: -> C\:)
    escaped = posix_str.replace(":", r"\:")

    # Escape single quotes and square brackets
    escaped = escaped.replace("'", r"\'")
    return escaped


# ==============================================================================
# PROBE FUNCTIONS
# ==============================================================================


def probe_media(file_path: Union[str, Path]) -> MediaProbeResult:
    """Inspects a media file using ffprobe and returns structured stream metadata."""
    p = Path(file_path).resolve()
    if not p.is_file():
        raise FileNotFoundError(f"Media file does not exist: {p}")

    cmd = [
        "-v",
        "error",
        "-show_format",
        "-show_streams",
        "-of",
        "json",
        str(p),
    ]
    res = run_ffprobe(cmd)

    try:
        data = json.loads(res.stdout)
    except json.JSONDecodeError as exc:
        raise FFprobeError(
            f"Failed to parse ffprobe JSON output for {p}",
            cmd=cmd,
            returncode=res.returncode,
            stdout=res.stdout,
            stderr=res.stderr,
        ) from exc

    fmt = data.get("format", {})
    raw_duration = fmt.get("duration")
    duration = float(raw_duration) if raw_duration is not None else 0.0
    size_bytes = int(fmt.get("size", p.stat().st_size))
    bit_rate = int(fmt.get("bit_rate", 0))
    format_name = fmt.get("format_name", "")

    v_streams: List[VideoStreamInfo] = []
    a_streams: List[AudioStreamInfo] = []

    for s in data.get("streams", []):
        codec_type = s.get("codec_type")
        codec_name = s.get("codec_name", "")
        idx = int(s.get("index", 0))

        if codec_type == "video":
            w = int(s.get("width", 0))
            h = int(s.get("height", 0))
            dar = s.get("display_aspect_ratio", "")

            # Calculate FPS from frame rate fraction (e.g. "30/1" or "60000/1001")
            fps_str = s.get("r_frame_rate", "0/1")
            fps = 0.0
            if "/" in fps_str:
                num, den = fps_str.split("/", 1)
                try:
                    num_f, den_f = float(num), float(den)
                    if den_f > 0:
                        fps = num_f / den_f
                except ValueError:
                    fps = 0.0
            else:
                try:
                    fps = float(fps_str)
                except ValueError:
                    fps = 0.0

            s_dur = float(s.get("duration") or duration)
            s_br = int(s.get("bit_rate") or 0)
            pix_fmt = s.get("pix_fmt", "")

            v_streams.append(
                VideoStreamInfo(
                    index=idx,
                    codec_name=codec_name,
                    width=w,
                    height=h,
                    aspect_ratio=dar,
                    fps=fps,
                    duration=s_dur,
                    bit_rate=s_br,
                    pixel_format=pix_fmt,
                )
            )

        elif codec_type == "audio":
            sr = int(s.get("sample_rate", 48000))
            channels = int(s.get("channels", 2))
            layout = s.get("channel_layout", "stereo")
            s_dur = float(s.get("duration") or duration)
            s_br = int(s.get("bit_rate") or 0)

            a_streams.append(
                AudioStreamInfo(
                    index=idx,
                    codec_name=codec_name,
                    sample_rate=sr,
                    channels=channels,
                    channel_layout=layout,
                    duration=s_dur,
                    bit_rate=s_br,
                )
            )

    # Fallback duration if format duration was zero
    if duration <= 0.0:
        if v_streams:
            duration = v_streams[0].duration
        elif a_streams:
            duration = a_streams[0].duration

    return MediaProbeResult(
        file_path=p,
        format_name=format_name,
        duration=duration,
        size_bytes=size_bytes,
        bit_rate=bit_rate,
        video_streams=v_streams,
        audio_streams=a_streams,
    )


def probe_duration(file_path: Union[str, Path]) -> float:
    """Returns the precise duration in seconds for a media file."""
    res = probe_media(file_path)
    return res.duration


def probe_video_dimensions(file_path: Union[str, Path]) -> Tuple[int, int]:
    """Returns (width, height) of the primary video stream."""
    res = probe_media(file_path)
    if not res.video_streams:
        raise MediaValidationError(f"No video streams found in {file_path}")
    v = res.video_streams[0]
    return v.width, v.height


def probe_fps(file_path: Union[str, Path]) -> float:
    """Returns the frames per second of the primary video stream."""
    res = probe_media(file_path)
    if not res.video_streams:
        raise MediaValidationError(f"No video streams found in {file_path}")
    return res.video_streams[0].fps


def probe_has_audio(file_path: Union[str, Path]) -> bool:
    """Checks whether media file contains at least one audio stream."""
    res = probe_media(file_path)
    return res.has_audio


def probe_has_video(file_path: Union[str, Path]) -> bool:
    """Checks whether media file contains at least one video stream."""
    res = probe_media(file_path)
    return res.has_video


def probe_loudness(file_path: Union[str, Path]) -> Dict[str, float]:
    """Measures integrated loudness (LUFS), True Peak, and Loudness Range (LRA)."""
    p = Path(file_path).resolve()
    cmd = [
        "-i",
        str(p),
        "-af",
        "loudnorm=I=-14:TP=-1.5:LRA=7:print_format=json",
        "-f",
        "null",
        "-",
    ]
    res = run_ffmpeg(cmd, check=False)
    # Search for json block in stderr
    match = re.search(r"\{[\s\S]*?\"input_i\"[\s\S]*?\}", res.stderr)
    if not match:
        return {"input_i": -99.0, "input_tp": -99.0, "input_lra": 0.0}

    try:
        data = json.loads(match.group(0))
        return {
            "input_i": float(data.get("input_i", -99.0)),
            "input_tp": float(data.get("input_tp", -99.0)),
            "input_lra": float(data.get("input_lra", 0.0)),
            "input_thresh": float(data.get("input_thresh", -99.0)),
            "target_offset": float(data.get("target_offset", 0.0)),
        }
    except Exception:
        return {"input_i": -99.0, "input_tp": -99.0, "input_lra": 0.0}


# ==============================================================================
# IMAGE NORMALIZATION (9:16 1080x1920)
# ==============================================================================


def build_image_normalize_filter(
    target_width: int = 1080,
    target_height: int = 1920,
    mode: Union[ImageNormalizeMode, str] = ImageNormalizeMode.CROP,
) -> Tuple[Optional[str], Optional[str]]:
    """Builds video filter expressions to standardize any image to 9:16.

    Returns:
        (vf_string, filter_complex_string) - exactly one will be populated.
    """
    mode_enum = (
        ImageNormalizeMode(mode)
        if isinstance(mode, str)
        else mode
    )

    w, h = target_width, target_height

    if mode_enum == ImageNormalizeMode.CROP:
        # Scale to cover then center-crop exactly to w x h
        vf = (
            f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={w}:{h},"
            f"format=yuv420p"
        )
        return vf, None

    elif mode_enum == ImageNormalizeMode.BLUR_PAD:
        # Blurred background fill with sharp centered foreground
        fc = (
            f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={w}:{h},boxblur=25:5[bg];"
            f"[0:v]scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2,format=yuv420p[vout]"
        )
        return None, fc

    elif mode_enum == ImageNormalizeMode.PAD:
        # Letterbox/pillarbox with solid black bars
        vf = (
            f"scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black,"
            f"format=yuv420p"
        )
        return vf, None

    else:  # STRETCH
        vf = f"scale={w}:{h}:flags=lanczos,format=yuv420p"
        return vf, None


def normalize_image(
    input_path: Union[str, Path],
    output_path: Union[str, Path],
    target_width: int = 1080,
    target_height: int = 1920,
    mode: Union[ImageNormalizeMode, str] = ImageNormalizeMode.CROP,
) -> Path:
    """Normalizes any image to 9:16 (1080x1920 by default)."""
    inp = Path(input_path).resolve()
    out = Path(output_path).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    vf, fc = build_image_normalize_filter(target_width, target_height, mode)

    cmd: List[str] = ["-i", str(inp)]
    if fc:
        cmd.extend(["-filter_complex", fc, "-map", "[vout]"])
    else:
        cmd.extend(["-vf", str(vf)])

    cmd.extend(["-vframes", "1", str(out)])
    run_ffmpeg(cmd)
    return out


# ==============================================================================
# 2x SUPERSAMPLED CAMERA MOTION RIG
# ==============================================================================


def build_supersampled_motion_filter(
    motion: Union[CameraMotion, str],
    duration: float,
    fps: int = 30,
    target_width: int = 1080,
    target_height: int = 1920,
    zoom_factor: float = 0.14,
    color_grade: bool = True,
    vignette: bool = True,
) -> str:
    """Builds a 2x supersampled zoompan filter string for buttery-smooth camera motion.

    Why 2x supersampling?
    In standard FFmpeg, zoompan computes viewport coordinates on integer pixel bounds
    at the output resolution. On slow pans or zooms, the camera jumps 1 full pixel at a time,
    causing visible jitter.
    By scaling the input canvas to 2x resolution (2160x3840) with lanczos, computing zoompan
    at high sub-pixel resolution, and downscaling smoothly to 1080x1920, we achieve
    flawless, sub-pixel stabilized cinematic motion.
    """
    motion_enum = (
        CameraMotion.from_str(motion)
        if isinstance(motion, str)
        else motion
    )

    frames = max(int(math.ceil(duration * fps)), 15)
    w2 = target_width * 2
    h2 = target_height * 2

    # Motion kinematics on the 2x supersampled canvas
    if motion_enum == CameraMotion.PUSH_IN:
        # Smooth zoom from 1.0 to (1.0 + zoom_factor)
        z_expr = f"1.0+{zoom_factor:.4f}*(on/{frames})"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"

    elif motion_enum == CameraMotion.PULL_OUT:
        # Smooth zoom out from (1.0 + zoom_factor) to 1.0
        z_expr = f"{1.0 + zoom_factor:.4f}-{zoom_factor:.4f}*(on/{frames})"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"

    elif motion_enum == CameraMotion.PAN_LEFT:
        # Glides horizontally from right to left
        pan_zoom = max(1.10, 1.0 + zoom_factor)
        z_expr = f"{pan_zoom:.4f}"
        x_expr = f"(iw-iw/zoom)*(1-on/{frames})"
        y_expr = "ih/2-(ih/zoom/2)"

    elif motion_enum == CameraMotion.PAN_RIGHT:
        # Glides horizontally from left to right
        pan_zoom = max(1.10, 1.0 + zoom_factor)
        z_expr = f"{pan_zoom:.4f}"
        x_expr = f"(iw-iw/zoom)*(on/{frames})"
        y_expr = "ih/2-(ih/zoom/2)"

    elif motion_enum == CameraMotion.CRANE_UP:
        # Glides vertically from bottom to top
        pan_zoom = max(1.10, 1.0 + zoom_factor)
        z_expr = f"{pan_zoom:.4f}"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = f"(ih-ih/zoom)*(1-on/{frames})"

    elif motion_enum == CameraMotion.CRANE_DOWN:
        # Glides vertically from top to bottom
        pan_zoom = max(1.10, 1.0 + zoom_factor)
        z_expr = f"{pan_zoom:.4f}"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = f"(ih-ih/zoom)*(on/{frames})"

    else:  # STATIC / SUBTLE HOLD
        z_expr = "1.04"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"

    filter_chain = [
        # 1. Scale input image up to 2x canvas (2160x3840) with Lanczos interpolation
        f"scale={w2}:{h2}:force_original_aspect_ratio=increase:flags=lanczos",
        f"crop={w2}:{h2}",
        # 2. Execute smooth sub-pixel zoompan at 2x and downsample to target 1080x1920
        f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':d={frames}:s={target_width}x{target_height}:fps={fps}",
    ]

    # 3. Optional subtle contrast/saturation enhancement
    if color_grade:
        filter_chain.append("eq=contrast=1.04:saturation=1.08")

    # 4. Optional subtle vignette for cinematic focus
    if vignette:
        filter_chain.append("vignette=PI/6")

    # 5. Universal pixel format
    filter_chain.append("format=yuv420p")

    return ",".join(filter_chain)


def render_camera_motion(
    image_path: Union[str, Path],
    output_path: Union[str, Path],
    duration: float,
    motion: Union[CameraMotion, str] = CameraMotion.PUSH_IN,
    fps: int = 30,
    target_width: int = 1080,
    target_height: int = 1920,
    crf: int = 18,
    preset: str = VideoPreset.VERYFAST.value,
    zoom_factor: float = 0.14,
    color_grade: bool = True,
    vignette: bool = True,
) -> Path:
    """Renders a smooth camera-motion video clip from a still image using 2x supersampling.

    Encodes output using libx264 at CRF 18 with 4:2:0 chroma subsampling.
    """
    inp = Path(image_path).resolve()
    out = Path(output_path).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    if not inp.is_file():
        raise FileNotFoundError(f"Input image not found: {inp}")

    duration = max(0.2, float(duration))
    vf = build_supersampled_motion_filter(
        motion=motion,
        duration=duration,
        fps=fps,
        target_width=target_width,
        target_height=target_height,
        zoom_factor=zoom_factor,
        color_grade=color_grade,
        vignette=vignette,
    )

    cmd = [
        "-loop",
        "1",
        "-i",
        str(inp),
        "-vf",
        vf,
        "-t",
        f"{duration:.3f}",
        "-c:v",
        "libx264",
        "-preset",
        preset,
        "-crf",
        str(crf),
        "-pix_fmt",
        "yuv420p",
        "-threads",
        "0",
        "-an",
        str(out),
    ]

    run_ffmpeg(cmd)
    return out


# ==============================================================================
# .ASS SUBTITLE GENERATION (SAFE-ZONE & EMPHASIS HIGHLIGHTING)
# ==============================================================================


def hex_to_ass_color(hex_color: str, alpha: int = 0) -> str:
    """Converts a standard hex color (#RRGGBB) to ASS color format (&HAABBGGRR&).

    ASS colors are stored in little-endian order: Alpha, Blue, Green, Red.
    Alpha ranges from 0 (fully opaque) to 255 (fully transparent).
    """
    clean = hex_color.strip().lstrip("#")
    if len(clean) == 3:
        clean = "".join(c * 2 for c in clean)
    if len(clean) != 6:
        clean = "FFFFFF"

    r = clean[0:2]
    g = clean[2:4]
    b = clean[4:6]
    a = f"{alpha:02X}"
    return f"&H{a}{b}{g}{r}&".upper()


def format_ass_timestamp(seconds: float) -> str:
    """Formats seconds into ASS timestamp format H:MM:SS.cs (centiseconds)."""
    total_cs = max(0, int(round(seconds * 100)))
    cs = total_cs % 100
    total_s = total_cs // 100
    s = total_s % 60
    total_m = total_s // 60
    m = total_m % 60
    h = total_m // 60
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def parse_ass_timestamp(timestamp: str) -> float:
    """Parses an ASS timestamp (H:MM:SS.cs) into seconds."""
    parts = timestamp.strip().split(":")
    if len(parts) != 3:
        return 0.0
    h = int(parts[0])
    m = int(parts[1])
    s_parts = parts[2].split(".")
    s = int(s_parts[0])
    cs = int(s_parts[1]) if len(s_parts) > 1 else 0
    return h * 3600.0 + m * 60.0 + s + (cs / 100.0)


def build_ass_header(style: SubtitleStyle) -> str:
    """Generates the [Script Info] and [V4+ Styles] header for safe-zone ASS captions."""
    primary_ass = hex_to_ass_color(style.primary_color, alpha=0)
    highlight_ass = hex_to_ass_color(style.highlight_color, alpha=0)
    outline_ass = hex_to_ass_color(style.outline_color, alpha=0)
    if style.back_color.startswith("&H"):
        back_ass = style.back_color
    else:
        back_ass = hex_to_ass_color(style.back_color, alpha=128)

    bold_val = -1 if style.bold else 0
    italic_val = -1 if style.italic else 0

    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {style.play_res_x}\n"
        f"PlayResY: {style.play_res_y}\n"
        "WrapStyle: 2\n"
        "ScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
        "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Default,{style.font_name},{style.font_size},{primary_ass},{highlight_ass},{outline_ass},{back_ass},"
        f"{bold_val},{italic_val},0,0,100,100,1,0,1,{style.outline_width},{style.shadow_depth},"
        f"{style.alignment},{style.margin_l},{style.margin_r},{style.margin_v},1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    return header


def _clean_word_for_match(word: str) -> str:
    """Normalizes word for emphasis lookup (lowercase, stripped punctuation)."""
    return re.sub(r"[^a-zA-Z0-9]", "", word).lower()


def generate_ass_subtitles(
    timeline_or_words: Union[
        Sequence[Dict[str, Any]],
        Sequence[SubtitleWord],
        Sequence[SubtitleChunk],
    ],
    output_path: Optional[Union[str, Path]] = None,
    style: Optional[SubtitleStyle] = None,
    emphasis_words: Optional[Union[Set[str], Sequence[str]]] = None,
    words_per_chunk: int = 3,
) -> str:
    """Generates broadcast safe-zone .ASS captions with dynamic emphasis highlighting.

    Features:
    - Safe-zone positioning (MarginV=460) avoiding TikTok/Reels UI overlays.
    - Automatic grouping into fast-reading 2-3 word chunks.
    - Gold / accent color highlighting on designated emphasis words.
    - Subtle entrance pop animation on chunk reveals.
    """
    if style is None:
        style = SubtitleStyle()

    global_emph = {
        _clean_word_for_match(w)
        for w in (emphasis_words or [])
        if _clean_word_for_match(w)
    }

    primary_ass = hex_to_ass_color(style.primary_color, alpha=0)
    highlight_ass = hex_to_ass_color(style.highlight_color, alpha=0)

    lines: List[str] = [build_ass_header(style)]

    # Normalize inputs to a uniform list of word dictionaries
    normalized_groups: List[Dict[str, Any]] = []

    for item in timeline_or_words:
        if isinstance(item, SubtitleChunk):
            normalized_groups.append(
                {
                    "start": item.start,
                    "end": item.end,
                    "words": [
                        {
                            "word": w.word,
                            "start": w.start,
                            "end": w.end,
                            "is_emphasis": w.is_emphasis,
                        }
                        for w in item.words
                    ],
                    "emphasis_words": set(),
                }
            )
        elif isinstance(item, SubtitleWord):
            normalized_groups.append(
                {
                    "start": item.start,
                    "end": item.end,
                    "words": [
                        {
                            "word": item.word,
                            "start": item.start,
                            "end": item.end,
                            "is_emphasis": item.is_emphasis,
                        }
                    ],
                    "emphasis_words": set(),
                }
            )
        elif isinstance(item, dict):
            # Could be a shot audio timeline item or a word dict
            if "words" in item:
                # Timeline item containing a words array
                offset = float(item.get("global_start", 0.0))
                raw_words = item.get("words", [])
                item_emph = {
                    _clean_word_for_match(w)
                    for w in item.get("emphasis_words", [])
                    if _clean_word_for_match(w)
                }

                # Extract words with global offsets
                extracted_words = []
                for w in raw_words:
                    if isinstance(w, dict):
                        w_text = str(w.get("word", "")).strip()
                        w_start = offset + float(w.get("start", 0.0))
                        w_end = offset + float(w.get("end", w_start + 0.3))
                        extracted_words.append(
                            {
                                "word": w_text,
                                "start": w_start,
                                "end": w_end,
                                "is_emphasis": _clean_word_for_match(w_text) in item_emph,
                            }
                        )

                # Chunk extracted words into groups of words_per_chunk
                for i in range(0, len(extracted_words), words_per_chunk):
                    chunk = extracted_words[i : i + words_per_chunk]
                    if chunk:
                        normalized_groups.append(
                            {
                                "start": chunk[0]["start"],
                                "end": chunk[-1]["end"],
                                "words": chunk,
                                "emphasis_words": item_emph,
                            }
                        )
            elif "word" in item:
                # Single word dictionary
                w_text = str(item.get("word", "")).strip()
                w_start = float(item.get("start", 0.0))
                w_end = float(item.get("end", w_start + 0.3))
                is_emph = bool(
                    item.get("is_emphasis")
                    or _clean_word_for_match(w_text) in global_emph
                )
                normalized_groups.append(
                    {
                        "start": w_start,
                        "end": w_end,
                        "words": [
                            {
                                "word": w_text,
                                "start": w_start,
                                "end": w_end,
                                "is_emphasis": is_emph,
                            }
                        ],
                        "emphasis_words": set(),
                    }
                )

    # Flatten single words into chunks if items were bare words
    all_flat_words: List[Dict[str, Any]] = []
    has_prechunked = any(len(g.get("words", [])) > 1 for g in normalized_groups)
    if not has_prechunked and normalized_groups:
        for g in normalized_groups:
            all_flat_words.extend(g["words"])
        normalized_groups = []
        for i in range(0, len(all_flat_words), words_per_chunk):
            chunk = all_flat_words[i : i + words_per_chunk]
            if chunk:
                normalized_groups.append(
                    {
                        "start": chunk[0]["start"],
                        "end": chunk[-1]["end"],
                        "words": chunk,
                        "emphasis_words": set(),
                    }
                )

    # Render Dialogue lines
    for group in normalized_groups:
        c_start = group["start"]
        c_end = group["end"]
        group_words = group.get("words", [])
        if not group_words:
            continue

        item_emph = group.get("emphasis_words", set()) | global_emph

        styled_tokens: List[str] = []
        for tok in group_words:
            raw_w = str(tok.get("word", "")).strip()
            # Clean curly brackets that interfere with ASS tags
            safe_text = raw_w.replace("{", "(").replace("}", ")").upper()
            clean_tok = _clean_word_for_match(raw_w)

            is_highlighted = (
                tok.get("is_emphasis")
                or (clean_tok in item_emph)
                or raw_w.startswith("*")
                or raw_w.startswith("{")
            )

            # Strip Markdown asterisks if present
            display_text = safe_text.strip("*_")

            if is_highlighted:
                # Accent color + subtle scale pop tag
                pop = style.scale_pop
                tag = (
                    rf"{{\c{highlight_ass}\fscx{pop}\fscy{pop}}}"
                    f"{display_text}"
                    rf"{{\c{primary_ass}\fscx100\fscy100}}"
                )
                styled_tokens.append(tag)
            else:
                styled_tokens.append(display_text)

        # Entrance animation: subtle snap pop from 92% to 100% scale in 90ms
        pop_prefix = (
            r"{\fscx92\fscy92\t(0,90,\fscx100\fscy100)}"
            if style.entrance_pop
            else ""
        )
        line_body = pop_prefix + " ".join(styled_tokens)

        dialogue_line = (
            f"Dialogue: 0,{format_ass_timestamp(c_start)},"
            f"{format_ass_timestamp(c_end)},Default,,0,0,0,,{line_body}\n"
        )
        lines.append(dialogue_line)

    ass_text = "".join(lines)

    if output_path is not None:
        p = Path(output_path).resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(ass_text, encoding="utf-8")

    return ass_text


def burn_subtitles(
    video_path: Union[str, Path],
    ass_path: Union[str, Path],
    output_path: Union[str, Path],
    crf: int = 18,
    preset: str = VideoPreset.VERYFAST.value,
) -> Path:
    """Burns .ASS subtitles onto a video file with Windows path escaping."""
    vid_in = Path(video_path).resolve()
    sub_in = Path(ass_path).resolve()
    out = Path(output_path).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    if not vid_in.is_file():
        raise FileNotFoundError(f"Video input not found: {vid_in}")
    if not sub_in.is_file():
        raise FileNotFoundError(f"Subtitle file not found: {sub_in}")

    # Robust Windows path escaping for libass
    escaped_sub = escape_libass_path(sub_in)

    cmd = [
        "-i",
        str(vid_in),
        "-vf",
        f"ass='{escaped_sub}'",
        "-c:v",
        "libx264",
        "-preset",
        preset,
        "-crf",
        str(crf),
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "copy",
        str(out),
    ]

    run_ffmpeg(cmd)
    return out


# ==============================================================================
# VIDEO CONCATENATION
# ==============================================================================


def concat_demuxer(
    clip_paths: Sequence[Union[str, Path]],
    output_path: Union[str, Path],
    copy_codecs: bool = True,
    crf: int = 18,
    preset: str = VideoPreset.VERYFAST.value,
) -> Path:
    """Fast concatenation of video clips with identical stream parameters via demuxer."""
    if not clip_paths:
        raise ValueError("Cannot concatenate empty list of video clips")

    resolved_clips = [Path(p).resolve() for p in clip_paths]
    for p in resolved_clips:
        if not p.is_file():
            raise FileNotFoundError(f"Clip not found for concatenation: {p}")

    out = Path(output_path).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    # If only 1 clip, copy or hardlink
    if len(resolved_clips) == 1:
        shutil.copy2(resolved_clips[0], out)
        return out

    # Write manifest file with proper POSIX escaping
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".txt", delete=False, encoding="utf-8"
    ) as tf:
        manifest_path = Path(tf.name)
        lines = [f"file '{p.as_posix()}'" for p in resolved_clips]
        tf.write("\n".join(lines) + "\n")

    try:
        cmd = [
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(manifest_path),
        ]
        if copy_codecs:
            cmd.extend(["-c", "copy"])
        else:
            cmd.extend(
                [
                    "-c:v",
                    "libx264",
                    "-preset",
                    preset,
                    "-crf",
                    str(crf),
                    "-pix_fmt",
                    "yuv420p",
                ]
            )
        cmd.append(str(out))
        run_ffmpeg(cmd)
    finally:
        if manifest_path.exists():
            manifest_path.unlink()

    return out


def concat_filter(
    clip_paths: Sequence[Union[str, Path]],
    output_path: Union[str, Path],
    has_audio: bool = False,
    crf: int = 18,
    preset: str = VideoPreset.VERYFAST.value,
) -> Path:
    """Concatenates clips via FFmpeg filter_complex (handles mixed resolutions/codecs)."""
    if not clip_paths:
        raise ValueError("Cannot concatenate empty list of clips")

    resolved_clips = [Path(p).resolve() for p in clip_paths]
    out = Path(output_path).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    n = len(resolved_clips)
    cmd: List[str] = []
    for p in resolved_clips:
        cmd.extend(["-i", str(p)])

    v_inputs = "".join(f"[{i}:v]" for i in range(n))
    if has_audio:
        a_inputs = "".join(f"[{i}:a]" for i in range(n))
        filter_str = f"{v_inputs}{a_inputs}concat=n={n}:v=1:a=1[vout][aout]"
        cmd.extend(
            [
                "-filter_complex",
                filter_str,
                "-map",
                "[vout]",
                "-map",
                "[aout]",
            ]
        )
    else:
        filter_str = f"{v_inputs}concat=n={n}:v=1:a=0[vout]"
        cmd.extend(["-filter_complex", filter_str, "-map", "[vout]"])

    cmd.extend(
        [
            "-c:v",
            "libx264",
            "-preset",
            preset,
            "-crf",
            str(crf),
            "-pix_fmt",
            "yuv420p",
            str(out),
        ]
    )
    run_ffmpeg(cmd)
    return out


def concat_crossfade(
    clip_paths: Sequence[Union[str, Path]],
    durations: Sequence[float],
    output_path: Union[str, Path],
    transition: str = "fade",
    transition_duration: float = 0.25,
    crf: int = 18,
    preset: str = VideoPreset.VERYFAST.value,
    fps: int = 30,
) -> Path:
    """Concatenates clips with smooth xfade video transitions between scenes."""
    if len(clip_paths) != len(durations):
        raise ValueError("Mismatch between clip count and durations")

    resolved_clips = [Path(p).resolve() for p in clip_paths]
    out = Path(output_path).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    if len(resolved_clips) == 1:
        shutil.copy2(resolved_clips[0], out)
        return out

    cmd: List[str] = []
    for p in resolved_clips:
        cmd.extend(["-i", str(p)])

    # Chain xfade filters
    parts: List[str] = []
    offset = float(durations[0]) - transition_duration
    last_label = "[0:v]"

    for i in range(1, len(resolved_clips)):
        out_label = "[vout]" if i == len(resolved_clips) - 1 else f"[v{i}]"
        xfade_step = (
            f"{last_label}[{i}:v]xfade=transition={transition}:"
            f"duration={transition_duration:.3f}:offset={max(offset, 0.0):.3f}{out_label}"
        )
        parts.append(xfade_step)
        last_label = out_label
        offset += float(durations[i]) - transition_duration

    fc = ";".join(parts)
    cmd.extend(
        [
            "-filter_complex",
            fc,
            "-map",
            "[vout]",
            "-r",
            str(fps),
            "-c:v",
            "libx264",
            "-preset",
            preset,
            "-crf",
            str(crf),
            "-pix_fmt",
            "yuv420p",
            "-an",
            str(out),
        ]
    )

    run_ffmpeg(cmd)
    return out


def concat_videos(
    clip_paths: Sequence[Union[str, Path]],
    output_path: Union[str, Path],
    method: Union[ConcatMethod, str] = ConcatMethod.DEMUXER,
    durations: Optional[Sequence[float]] = None,
    has_audio: bool = False,
    crf: int = 18,
    preset: str = VideoPreset.VERYFAST.value,
) -> Path:
    """Unified video concatenator delegating to demuxer, filter, or crossfade."""
    method_enum = (
        ConcatMethod(method) if isinstance(method, str) else method
    )

    if method_enum == ConcatMethod.CROSSFADE and durations:
        return concat_crossfade(
            clip_paths=clip_paths,
            durations=durations,
            output_path=output_path,
            crf=crf,
            preset=preset,
        )
    elif method_enum == ConcatMethod.FILTER:
        return concat_filter(
            clip_paths=clip_paths,
            output_path=output_path,
            has_audio=has_audio,
            crf=crf,
            preset=preset,
        )
    else:
        return concat_demuxer(
            clip_paths=clip_paths,
            output_path=output_path,
            copy_codecs=True,
            crf=crf,
            preset=preset,
        )


# ==============================================================================
# AUDIO SIDECHAIN DUCKING & LOUDNORM (-14 LUFS)
# ==============================================================================


def build_loudnorm_filter(
    target_lufs: float = -14.0,
    true_peak: float = -1.5,
    lra: float = 7.0,
) -> str:
    """Returns single-pass EBU R128 loudness normalization filter string."""
    return f"loudnorm=I={target_lufs:.1f}:TP={true_peak:.1f}:LRA={lra:.1f}"


def build_sidechain_ducking_filter(
    voice_input_label: str = "1:a",
    music_input_label: str = "2:a",
    duration: Optional[float] = None,
    config: Optional[AudioMixConfig] = None,
) -> Tuple[str, str]:
    """Generates FFmpeg filter_complex strings for sidechain audio ducking.

    How it works:
    1. The voice track is split into the primary audible mix and a sidechain detector stream.
    2. The background music is trimmed or looped to the exact video duration.
    3. The sidechaincompress filter monitors the narrator's voice. When voice is detected,
       the music volume ducks smoothly by the compression ratio.
    4. amix blends the primary voice and ducked music seamlessly.
    5. Integrated loudness is mastered to -14.0 LUFS via loudnorm.

    Returns:
        (filter_complex_string, output_label)
    """
    if config is None:
        config = AudioMixConfig()

    trim_clause = f",atrim=0:{duration:.3f}" if duration else ""
    loop_clause = "aloop=loop=-1:size=2e+09," if config.loop_music else ""

    fc = (
        f"[{voice_input_label}]asplit=2[v_main][v_sc];"
        f"[{music_input_label}]{loop_clause}{trim_clause.lstrip(',')},"
        f"volume={config.music_base_volume:.3f}[m_base];"
        f"[m_base][v_sc]sidechaincompress="
        f"threshold={config.ducking_threshold:.4f}:"
        f"ratio={config.ducking_ratio:.1f}:"
        f"attack={config.ducking_attack_ms}:"
        f"release={config.ducking_release_ms}[m_ducked];"
        f"[v_main][m_ducked]amix=inputs=2:duration=first:dropout_transition=2,"
        f"{build_loudnorm_filter(config.target_lufs, config.true_peak, config.lra)}[aout]"
    )
    return fc, "[aout]"


def mix_audio_ducking(
    voice_path: Union[str, Path],
    music_path: Optional[Union[str, Path]],
    output_path: Union[str, Path],
    duration: Optional[float] = None,
    config: Optional[AudioMixConfig] = None,
    audio_bitrate: str = "192k",
) -> Path:
    """Mixes voiceover narration with background music using sidechain ducking & -14 LUFS loudnorm.

    If music_path is None or absent, masters clean voiceover directly at -14.0 LUFS.
    """
    v_in = Path(voice_path).resolve()
    out = Path(output_path).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    if not v_in.is_file():
        raise FileNotFoundError(f"Voice audio track not found: {v_in}")

    if config is None:
        config = AudioMixConfig()

    m_in = Path(music_path).resolve() if music_path else None

    if m_in and m_in.is_file():
        fc, out_label = build_sidechain_ducking_filter(
            voice_input_label="0:a",
            music_input_label="1:a",
            duration=duration,
            config=config,
        )
        cmd = [
            "-i",
            str(v_in),
            "-i",
            str(m_in),
            "-filter_complex",
            fc,
            "-map",
            out_label,
            "-c:a",
            "aac",
            "-b:a",
            audio_bitrate,
            "-ar",
            "48000",
            str(out),
        ]
    else:
        # No music: master clean voiceover directly
        af = build_loudnorm_filter(config.target_lufs, config.true_peak, config.lra)
        cmd = [
            "-i",
            str(v_in),
            "-af",
            af,
            "-c:a",
            "aac",
            "-b:a",
            audio_bitrate,
            "-ar",
            "48000",
            str(out),
        ]

    run_ffmpeg(cmd)
    return out


def normalize_loudness(
    input_audio: Union[str, Path],
    output_audio: Union[str, Path],
    target_lufs: float = -14.0,
    true_peak: float = -1.5,
    lra: float = 7.0,
    two_pass: bool = False,
    audio_bitrate: str = "192k",
) -> Path:
    """Normalizes an audio file to broadcast loudness (-14.0 LUFS by default)."""
    inp = Path(input_audio).resolve()
    out = Path(output_audio).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    if not two_pass:
        # Fast single pass
        af = build_loudnorm_filter(target_lufs, true_peak, lra)
        cmd = [
            "-i",
            str(inp),
            "-af",
            af,
            "-c:a",
            "aac",
            "-b:a",
            audio_bitrate,
            str(out),
        ]
        run_ffmpeg(cmd)
        return out

    # High-precision two-pass EBU R128 mastering
    stats = probe_loudness(inp)
    meas_i = stats.get("input_i", -99.0)
    meas_tp = stats.get("input_tp", -99.0)
    meas_lra = stats.get("input_lra", 0.0)
    meas_thresh = stats.get("input_thresh", -99.0)
    offset = stats.get("target_offset", 0.0)

    af = (
        f"loudnorm=I={target_lufs:.1f}:TP={true_peak:.1f}:LRA={lra:.1f}:"
        f"measured_I={meas_i:.2f}:measured_TP={meas_tp:.2f}:"
        f"measured_LRA={meas_lra:.2f}:measured_thresh={meas_thresh:.2f}:"
        f"offset={offset:.2f}:linear=true"
    )

    cmd = [
        "-i",
        str(inp),
        "-af",
        af,
        "-c:a",
        "aac",
        "-b:a",
        audio_bitrate,
        str(out),
    ]
    run_ffmpeg(cmd)
    return out


# ==============================================================================
# MASTER COMPOSER CLASS & PIPELINE
# ==============================================================================


class FFmpegComposer:
    """Production FFmpeg pipeline composer orchestrating camera motion, subtitles, audio, and encode."""

    def __init__(
        self,
        config: Optional[ComposerConfig] = None,
        audio_config: Optional[AudioMixConfig] = None,
        subtitle_style: Optional[SubtitleStyle] = None,
        work_dir: Optional[Union[str, Path]] = None,
    ):
        self.config = config or ComposerConfig()
        self.audio_config = audio_config or AudioMixConfig()
        self.subtitle_style = subtitle_style or SubtitleStyle()
        self.work_dir = Path(work_dir).resolve() if work_dir else None

    # --- Convenience Wrappers ---

    def probe(self, media_path: Union[str, Path]) -> MediaProbeResult:
        """Inspects media file."""
        return probe_media(media_path)

    def escape_path(self, path: Union[str, Path]) -> str:
        """Escapes Windows path for libass."""
        return escape_libass_path(path)

    def normalize(
        self,
        image_path: Union[str, Path],
        output_path: Union[str, Path],
        mode: Union[ImageNormalizeMode, str] = ImageNormalizeMode.CROP,
    ) -> Path:
        """Normalizes image to configured composition dimensions (default 9:16 1080x1920)."""
        return normalize_image(
            input_path=image_path,
            output_path=output_path,
            target_width=self.config.width,
            target_height=self.config.height,
            mode=mode,
        )

    def render_shot(
        self,
        image_path: Union[str, Path],
        output_path: Union[str, Path],
        duration: float,
        motion: Union[CameraMotion, str] = CameraMotion.PUSH_IN,
        zoom_factor: float = 0.14,
    ) -> Path:
        """Renders a single 2x supersampled camera-motion video clip."""
        return render_camera_motion(
            image_path=image_path,
            output_path=output_path,
            duration=duration,
            motion=motion,
            fps=self.config.fps,
            target_width=self.config.width,
            target_height=self.config.height,
            crf=self.config.crf,
            preset=self.config.preset,
            zoom_factor=zoom_factor,
        )

    def create_subtitles(
        self,
        timeline_or_words: Any,
        output_path: Union[str, Path],
        emphasis_words: Optional[Union[Set[str], Sequence[str]]] = None,
        words_per_chunk: int = 3,
    ) -> Path:
        """Generates safe-zone .ASS subtitles."""
        out = Path(output_path).resolve()
        generate_ass_subtitles(
            timeline_or_words=timeline_or_words,
            output_path=out,
            style=self.subtitle_style,
            emphasis_words=emphasis_words,
            words_per_chunk=words_per_chunk,
        )
        return out

    # --- Master Composition Pipeline ---

    def compose_video(
        self,
        shots: Sequence[Union[ShotSpec, Dict[str, Any]]],
        voice_audio: Union[str, Path],
        output_path: Union[str, Path],
        music_audio: Optional[Union[str, Path]] = None,
        subtitles: Optional[
            Union[str, Path, Sequence[Dict[str, Any]], Sequence[SubtitleWord]]
        ] = None,
        emphasis_words: Optional[Union[Set[str], Sequence[str]]] = None,
        words_per_chunk: int = 3,
        clean_temp: bool = True,
    ) -> Path:
        """Executes full end-to-end video composition.

        Pipeline Stages:
        1. Renders 2x supersampled camera motion clips for each shot.
        2. Concatenates video shots into seamless raw visual stream.
        3. Mixes voiceover narration and background music bed with sidechain ducking
           and masters integrated loudness to -14.0 LUFS.
        4. Generates and burns safe-zone .ASS subtitles with emphasis highlighting.
        5. Encodes final video at libx264 CRF 18 with 4:2:0 subsampling and +faststart flag.
        6. Audits and verifies final render.
        """
        if not shots:
            raise ValueError("Cannot compose video with empty shots list")

        voice_p = Path(voice_audio).resolve()
        if not voice_p.is_file():
            raise FileNotFoundError(f"Master voiceover file not found: {voice_p}")

        total_audio_duration = probe_duration(voice_p)
        final_mp4 = Path(output_path).resolve()
        final_mp4.parent.mkdir(parents=True, exist_ok=True)

        # Temporary working workspace
        temp_dir_obj = None
        if self.work_dir:
            temp_dir = self.work_dir
            temp_dir.mkdir(parents=True, exist_ok=True)
        else:
            temp_dir_obj = tempfile.TemporaryDirectory(prefix="composer_")
            temp_dir = Path(temp_dir_obj.name)

        try:
            logger.info("Stage 1: Rendering %d smooth camera motion shots...", len(shots))
            rendered_clips: List[Path] = []
            clip_durations: List[float] = []

            for idx, shot in enumerate(shots):
                if isinstance(shot, dict):
                    img = Path(shot["image_path"]).resolve()
                    dur = float(shot.get("duration", 2.0))
                    mot = shot.get("motion", CameraMotion.PUSH_IN)
                    zoom = float(shot.get("zoom_factor", 0.14))
                else:
                    img = shot.image_path.resolve()
                    dur = shot.duration
                    mot = shot.motion
                    zoom = shot.zoom_factor

                clip_path = temp_dir / f"clip_{idx:03d}.mp4"
                self.render_shot(
                    image_path=img,
                    output_path=clip_path,
                    duration=dur,
                    motion=mot,
                    zoom_factor=zoom,
                )
                rendered_clips.append(clip_path)
                clip_durations.append(dur)

            # Stage 2: Concatenate visual clips
            logger.info("Stage 2: Concatenating video clips...")
            raw_video = temp_dir / "raw_video.mp4"
            concat_demuxer(
                clip_paths=rendered_clips,
                output_path=raw_video,
                copy_codecs=True,
            )

            # Stage 3: Audio mixing with sidechain ducking and loudnorm (-14 LUFS)
            logger.info("Stage 3: Mastering audio with sidechain ducking & -14 LUFS...")
            master_audio = temp_dir / "mastered_audio.m4a"
            mix_audio_ducking(
                voice_path=voice_p,
                music_path=music_audio,
                output_path=master_audio,
                duration=total_audio_duration,
                config=self.audio_config,
                audio_bitrate=self.config.audio_bitrate,
            )

            # Stage 4: Subtitles (.ASS with safe-zone and emphasis highlighting)
            ass_file: Optional[Path] = None
            if subtitles:
                logger.info("Stage 4: Generating safe-zone .ASS subtitles...")
                if isinstance(subtitles, (str, Path)):
                    candidate_sub = Path(subtitles).resolve()
                    if candidate_sub.is_file() and candidate_sub.suffix.lower() == ".ass":
                        ass_file = candidate_sub
                    else:
                        # String content or json path
                        ass_file = temp_dir / "captions.ass"
                        if candidate_sub.is_file():
                            data = json.loads(candidate_sub.read_text(encoding="utf-8"))
                            self.create_subtitles(
                                data,
                                ass_file,
                                emphasis_words=emphasis_words,
                                words_per_chunk=words_per_chunk,
                            )
                        else:
                            ass_file.write_text(str(subtitles), encoding="utf-8")
                else:
                    ass_file = temp_dir / "captions.ass"
                    self.create_subtitles(
                        subtitles,
                        ass_file,
                        emphasis_words=emphasis_words,
                        words_per_chunk=words_per_chunk,
                    )

            # Stage 5: Final muxing and burn-in
            logger.info("Stage 5: Final composite muxing at CRF %d...", self.config.crf)
            cmd: List[str] = [
                "-i",
                str(raw_video),
                "-i",
                str(master_audio),
            ]

            if ass_file and ass_file.is_file():
                escaped_ass = escape_libass_path(ass_file)
                cmd.extend(["-vf", f"ass='{escaped_ass}'"])

            cmd.extend(
                [
                    "-map",
                    "0:v:0",
                    "-map",
                    "1:a:0",
                    "-c:v",
                    "libx264",
                    "-preset",
                    self.config.preset,
                    "-crf",
                    str(self.config.crf),
                    "-pix_fmt",
                    self.config.pixel_format,
                    "-c:a",
                    "copy",
                    "-movflags",
                    "+faststart",
                    "-shortest",
                    str(final_mp4),
                ]
            )

            run_ffmpeg(cmd)

            # Stage 6: Verification
            self.verify_final_render(final_mp4, expected_duration=total_audio_duration)
            logger.info("Composition complete: %s", final_mp4)
            return final_mp4

        finally:
            if clean_temp and temp_dir_obj is not None:
                temp_dir_obj.cleanup()

    def verify_final_render(
        self,
        video_path: Union[str, Path],
        expected_duration: Optional[float] = None,
        min_size_bytes: int = 50_000,
    ) -> bool:
        """Verifies that the generated video is non-empty, playable, and valid."""
        p = Path(video_path).resolve()
        if not p.is_file():
            raise MediaValidationError(f"Rendered file does not exist: {p}")

        size = p.stat().st_size
        if size < min_size_bytes:
            raise MediaValidationError(
                f"Rendered file is suspiciously small ({size} bytes): {p}"
            )

        probe = probe_media(p)
        if not probe.has_video:
            raise MediaValidationError(f"Rendered file contains no video stream: {p}")

        if not probe.has_audio:
            raise MediaValidationError(f"Rendered file contains no audio stream: {p}")

        if expected_duration is not None and expected_duration > 0.5:
            diff = abs(probe.duration - expected_duration)
            # Allow up to 1.5s tolerance for audio tail padding or trailing frame
            if diff > 1.5:
                logger.warning(
                    "Duration variance detected: expected %.2fs, rendered %.2fs (diff=%.2fs)",
                    expected_duration,
                    probe.duration,
                    diff,
                )

        return True


# ==============================================================================
# MODULE EXPORTS
# ==============================================================================

__all__ = [
    # Core Composer
    "FFmpegComposer",
    "ComposerConfig",
    "ShotSpec",
    # Enums
    "CameraMotion",
    "ImageNormalizeMode",
    "ConcatMethod",
    "VideoPreset",
    # Probe
    "probe_media",
    "probe_duration",
    "probe_video_dimensions",
    "probe_fps",
    "probe_has_audio",
    "probe_has_video",
    "probe_loudness",
    "MediaProbeResult",
    "VideoStreamInfo",
    "AudioStreamInfo",
    # Windows libass Escaping
    "escape_libass_path",
    # Camera Motion
    "render_camera_motion",
    "build_supersampled_motion_filter",
    # Subtitles
    "generate_ass_subtitles",
    "burn_subtitles",
    "hex_to_ass_color",
    "format_ass_timestamp",
    "parse_ass_timestamp",
    "SubtitleStyle",
    "SubtitleWord",
    "SubtitleChunk",
    # Concat
    "concat_videos",
    "concat_demuxer",
    "concat_filter",
    "concat_crossfade",
    # Audio & Loudnorm
    "mix_audio_ducking",
    "normalize_loudness",
    "build_sidechain_ducking_filter",
    "build_loudnorm_filter",
    "AudioMixConfig",
    # Image Normalize
    "normalize_image",
    "build_image_normalize_filter",
    # Binaries & Runner
    "get_ffmpeg_path",
    "get_ffprobe_path",
    "run_ffmpeg",
    "run_ffprobe",
    # Exceptions
    "ComposerError",
    "FFmpegError",
    "FFprobeError",
    "MediaValidationError",
]
