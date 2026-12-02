"""
Whisper speech-to-text transcription engine.

Key features:
- Lazy SDK imports for instant startup without importing heavy frameworks
- Dual-mode support: Local inference (faster-whisper, openai-whisper) and Cloud APIs (OpenAI Whisper, Groq Whisper)
- High-precision word-level timestamps and segment tracking
- Automatic spoken language detection and confidence scoring
- Subtitle and transcript export to SRT, WebVTT, JSON, and TSV
- Concurrent batch transcription for multiple audio/video files
- Full audio preprocessing: 16kHz mono resampling, normalization, video audio track extraction
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import datetime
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
    Callable,
    Dict,
    Iterable,
    List,
    Optional,
    Sequence,
    Tuple,
    Union,
)

logger = logging.getLogger("ai_platform.speech.whisper")


class TranscriberBackend(str, Enum):
    """Transcription execution backend."""
    AUTO = "auto"
    FASTER_WHISPER = "faster_whisper"
    OPENAI_WHISPER = "openai_whisper"
    OPENAI_API = "openai_api"
    GROQ_API = "groq_api"


class SubtitleFormat(str, Enum):
    """Subtitle file output formats."""
    SRT = "srt"
    VTT = "vtt"
    JSON = "json"
    TSV = "tsv"
    TXT = "txt"


@dataclass
class WordTimestamp:
    """Individual transcribed word with millisecond-precision timestamps."""
    word: str
    start: float  # seconds
    end: float  # seconds
    probability: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Segment:
    """A segment or phrase of transcribed speech."""
    id: int
    seek: int
    start: float  # seconds
    end: float  # seconds
    text: str
    tokens: List[int] = field(default_factory=list)
    temperature: float = 0.0
    avg_logprob: float = 0.0
    compression_ratio: float = 1.0
    no_speech_prob: float = 0.0
    words: List[WordTimestamp] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class LanguageDetectionResult:
    """Result of spoken language identification."""
    language: str
    probability: float
    all_probabilities: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class TranscriptionResult:
    """Complete structured transcription result."""
    text: str
    language: str
    language_probability: float = 1.0
    duration: float = 0.0  # seconds
    segments: List[Segment] = field(default_factory=list)
    words: List[WordTimestamp] = field(default_factory=list)
    backend_used: str = "auto"
    model_name: str = "base"

    def to_dict(self) -> Dict[str, Any]:
        """Convert result to serializable dictionary."""
        return {
            "text": self.text,
            "language": self.language,
            "language_probability": round(self.language_probability, 4),
            "duration": round(self.duration, 3),
            "backend_used": self.backend_used,
            "model_name": self.model_name,
            "segment_count": len(self.segments),
            "word_count": len(self.words),
            "segments": [s.to_dict() for s in self.segments],
            "words": [w.to_dict() for w in self.words],
        }

    def to_json(self, indent: int = 2) -> str:
        """Export transcription to JSON string."""
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)

    def to_srt(
        self,
        max_words_per_line: Optional[int] = None,
        max_line_width: Optional[int] = 42,
    ) -> str:
        """
        Export transcription to SubRip (.srt) subtitle format.
        If word timestamps are available and max_words_per_line is given,
        generates fine-grained subtitle lines optimized for video captions.
        """
        if self.words and max_words_per_line is not None and max_words_per_line > 0:
            return _words_to_srt(self.words, max_words=max_words_per_line)

        # Standard segment-based SRT
        lines = []
        for idx, seg in enumerate(self.segments, 1):
            start_str = _format_srt_time(seg.start)
            end_str = _format_srt_time(seg.end)
            text_str = seg.text.strip()
            if max_line_width and len(text_str) > max_line_width:
                text_str = _wrap_text(text_str, max_line_width)
            lines.append(f"{idx}\n{start_str} --> {end_str}\n{text_str}\n")
        return "\n".join(lines).strip() + "\n"

    def to_vtt(
        self,
        max_words_per_line: Optional[int] = None,
        max_line_width: Optional[int] = 42,
    ) -> str:
        """Export transcription to WebVTT (.vtt) format."""
        srt = self.to_srt(max_words_per_line=max_words_per_line, max_line_width=max_line_width)
        # WebVTT uses periods instead of commas for milliseconds
        vtt_body = re.sub(r"(\d{2}:\d{2}:\d{2}),(\d{3})", r"\1.\2", srt)
        return f"WEBVTT\n\n{vtt_body}"

    def to_tsv(self) -> str:
        """Export segments to Tab-Separated Values (start, end, text)."""
        lines = ["start\tend\ttext"]
        for s in self.segments:
            lines.append(f"{int(s.start * 1000)}\t{int(s.end * 1000)}\t{s.text.strip()}")
        return "\n".join(lines) + "\n"

    def save_subtitles(
        self,
        output_path: Union[str, Path],
        format: Union[str, SubtitleFormat] = SubtitleFormat.SRT,
        max_words_per_line: Optional[int] = None,
    ) -> str:
        """Save subtitle file to specified path in chosen format."""
        p = Path(output_path).resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        fmt = SubtitleFormat(str(format).lower())

        if fmt == SubtitleFormat.SRT:
            content = self.to_srt(max_words_per_line=max_words_per_line)
        elif fmt == SubtitleFormat.VTT:
            content = self.to_vtt(max_words_per_line=max_words_per_line)
        elif fmt == SubtitleFormat.JSON:
            content = self.to_json()
        elif fmt == SubtitleFormat.TSV:
            content = self.to_tsv()
        else:
            content = self.text

        with open(p, "w", encoding="utf-8") as f:
            f.write(content)
        return str(p)


def _format_srt_time(seconds: float) -> str:
    """Format seconds to SRT timestamp: HH:MM:SS,mmm"""
    if seconds < 0:
        seconds = 0.0
    td = datetime.timedelta(seconds=seconds)
    total_seconds = int(td.total_seconds())
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    secs = total_seconds % 60
    millis = int(round((seconds - total_seconds) * 1000))
    if millis >= 1000:
        secs += 1
        millis -= 1000
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def _wrap_text(text: str, max_chars: int) -> str:
    """Wrap subtitle line into two lines at word boundaries."""
    words = text.split()
    if len(words) <= 1:
        return text
    mid = len(words) // 2
    return " ".join(words[:mid]) + "\n" + " ".join(words[mid:])


def _words_to_srt(words: List[WordTimestamp], max_words: int = 6) -> str:
    """Group words into subtitle cues according to maximum words per line."""
    if not words:
        return ""
    cues = []
    chunk: List[WordTimestamp] = []
    for w in words:
        chunk.append(w)
        if len(chunk) >= max_words:
            st = chunk[0].start
            et = chunk[-1].end
            text = " ".join(item.word.strip() for item in chunk)
            cues.append((st, et, text))
            chunk = []
    if chunk:
        st = chunk[0].start
        et = chunk[-1].end
        text = " ".join(item.word.strip() for item in chunk)
        cues.append((st, et, text))

    lines = []
    for idx, (st, et, text) in enumerate(cues, 1):
        lines.append(f"{idx}\n{_format_srt_time(st)} --> {_format_srt_time(et)}\n{text}\n")
    return "\n".join(lines).strip() + "\n"


def preprocess_audio(
    audio_input: Union[str, Path, bytes],
    target_sr: int = 16000,
    to_mono: bool = True,
    normalize: bool = True,
    output_path: Optional[Union[str, Path]] = None,
) -> Path:
    """
    Preprocess any audio or video file for optimal Whisper recognition:
    - Extracts audio track from video formats (.mp4, .mov, .mkv, .webm, etc.)
    - Resamples to 16,000 Hz 16-bit PCM
    - Converts to single-channel mono
    - Applies peak normalization to prevent clipping and low-amplitude errors

    Returns:
        Path to the preprocessed 16kHz mono WAV file.
    """
    ffmpeg_exe = shutil.which("ffmpeg")
    temp_dir = Path(tempfile.gettempdir()) / "whisper_preprocess"
    temp_dir.mkdir(parents=True, exist_ok=True)

    # Resolve input to file
    input_file_to_clean: Optional[Path] = None
    if isinstance(audio_input, (bytes, bytearray)):
        input_path = temp_dir / f"input_{os.urandom(6).hex()}.tmp"
        input_path.write_bytes(audio_input)
        input_file_to_clean = input_path
    else:
        input_path = Path(audio_input).resolve()
        if not input_path.exists():
            raise FileNotFoundError(f"Audio file not found: {input_path}")

    if output_path is not None:
        target_out = Path(output_path).resolve()
        target_out.parent.mkdir(parents=True, exist_ok=True)
    else:
        target_out = temp_dir / f"processed_{input_path.stem}_{os.urandom(4).hex()}.wav"

    filter_chain = []
    if normalize:
        filter_chain.append("loudnorm=I=-16:LRA=11:TP=-1.5")

    try:
        if ffmpeg_exe:
            cmd = [
                ffmpeg_exe,
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-i",
                str(input_path),
                "-ar",
                str(target_sr),
            ]
            if to_mono:
                cmd.extend(["-ac", "1"])
            if filter_chain:
                cmd.extend(["-af", ",".join(filter_chain)])
            cmd.extend(["-f", "wav", "-c:a", "pcm_s16le", str(target_out)])

            subprocess.run(cmd, check=True, capture_output=True)
            return target_out
        else:
            # Fallback to soundfile / pydub
            try:
                import soundfile as sf
                import numpy as np

                data, sr = sf.read(str(input_path))
                if data.ndim > 1 and to_mono:
                    data = np.mean(data, axis=1)
                if sr != target_sr:
                    try:
                        import librosa

                        data = librosa.resample(data, orig_sr=sr, target_sr=target_sr)
                    except ImportError:
                        pass
                if normalize:
                    max_val = np.max(np.abs(data))
                    if max_val > 0:
                        data = data / max_val * 0.95
                sf.write(str(target_out), data, target_sr, subtype="PCM_16")
                return target_out
            except Exception as e:
                logger.warning(f"Python fallback audio preprocess failed: {e}. Using raw input.")
                return input_path
    finally:
        if input_file_to_clean and input_file_to_clean.exists():
            try:
                input_file_to_clean.unlink()
            except OSError:
                pass


class WhisperTranscriber:
    """
    Unified Whisper transcription client with lazy loading, multi-backend routing,
    word timestamp extraction, language detection, and batch processing.
    """

    def __init__(
        self,
        model_size: str = "base",
        backend: Union[str, TranscriberBackend] = TranscriberBackend.AUTO,
        device: str = "auto",
        compute_type: str = "auto",
        api_key: Optional[str] = None,
        groq_api_key: Optional[str] = None,
        download_root: Optional[Union[str, Path]] = None,
        cpu_threads: int = 4,
    ) -> None:
        self.model_size = model_size
        self.backend = TranscriberBackend(backend)
        self.device = device
        self.compute_type = compute_type
        self.api_key = api_key
        self.groq_api_key = groq_api_key
        self.download_root = str(download_root) if download_root else None
        self.cpu_threads = cpu_threads

        # Lazy model references
        self._faster_whisper_model = None
        self._openai_whisper_model = None
        self._openai_client = None
        self._groq_client = None

    # -------------------------------------------------------------------------
    # Lazy dependency loaders
    # -------------------------------------------------------------------------

    def _get_api_key(self, provider: str = "openai") -> Optional[str]:
        """Resolve API key from explicit instance key, settings, or os.environ."""
        if provider == "openai" and self.api_key:
            return self.api_key
        if provider == "groq" and self.groq_api_key:
            return self.groq_api_key

        try:
            from ai_platform.common.config.settings import settings

            key = settings.get_api_key(provider)
            if key:
                return key
        except ImportError:
            pass

        env_names = [f"{provider.upper()}_API_KEY", f"{provider.upper()}_KEY"]
        for env in env_names:
            val = os.getenv(env)
            if val:
                return val
        return None

    def _resolve_backend(self) -> TranscriberBackend:
        """Resolve AUTO backend to the best available implementation."""
        if self.backend != TranscriberBackend.AUTO:
            return self.backend

        # Check for faster-whisper first (fastest local inference)
        try:
            import faster_whisper  # noqa: F401

            return TranscriberBackend.FASTER_WHISPER
        except ImportError:
            pass

        # Check for openai-whisper
        try:
            import whisper  # noqa: F401

            return TranscriberBackend.OPENAI_WHISPER
        except ImportError:
            pass

        # Check for OpenAI API key
        if self._get_api_key("openai"):
            return TranscriberBackend.OPENAI_API

        # Check for Groq API key
        if self._get_api_key("groq"):
            return TranscriberBackend.GROQ_API

        # Fallback to faster-whisper
        return TranscriberBackend.FASTER_WHISPER

    def _load_faster_whisper(self):
        """Lazy load faster-whisper WhisperModel."""
        if self._faster_whisper_model is None:
            try:
                from faster_whisper import WhisperModel
            except ImportError as e:
                raise ImportError(
                    "faster-whisper is not installed. Install via: pip install faster-whisper"
                ) from e

            dev = self.device
            if dev == "auto":
                try:
                    import torch

                    dev = "cuda" if torch.cuda.is_available() else "cpu"
                except ImportError:
                    dev = "cpu"

            c_type = self.compute_type
            if c_type == "auto":
                c_type = "float16" if dev == "cuda" else "int8"

            logger.info(
                f"Loading faster-whisper model '{self.model_size}' on device '{dev}' ({c_type})..."
            )
            self._faster_whisper_model = WhisperModel(
                model_size_or_path=self.model_size,
                device=dev,
                compute_type=c_type,
                download_root=self.download_root,
                cpu_threads=self.cpu_threads,
            )
        return self._faster_whisper_model

    def _load_openai_whisper(self):
        """Lazy load official OpenAI whisper model."""
        if self._openai_whisper_model is None:
            try:
                import whisper
            except ImportError as e:
                raise ImportError(
                    "openai-whisper is not installed. Install via: pip install openai-whisper"
                ) from e

            dev = self.device
            if dev == "auto":
                try:
                    import torch

                    dev = "cuda" if torch.cuda.is_available() else "cpu"
                except ImportError:
                    dev = "cpu"

            logger.info(f"Loading openai-whisper model '{self.model_size}' on '{dev}'...")
            self._openai_whisper_model = whisper.load_model(
                name=self.model_size,
                device=dev,
                download_root=self.download_root,
            )
        return self._openai_whisper_model

    def _load_openai_client(self):
        """Lazy load OpenAI API client."""
        if self._openai_client is None:
            try:
                from openai import OpenAI
            except ImportError as e:
                raise ImportError("openai package is not installed. Install via: pip install openai") from e

            key = self._get_api_key("openai")
            if not key:
                raise ValueError("OpenAI API key not found for Whisper API transcription.")
            self._openai_client = OpenAI(api_key=key)
        return self._openai_client

    def _load_groq_client(self):
        """Lazy load Groq API client."""
        if self._groq_client is None:
            try:
                from groq import Groq
            except ImportError as e:
                raise ImportError("groq package is not installed. Install via: pip install groq") from e

            key = self._get_api_key("groq")
            if not key:
                raise ValueError("Groq API key not found for Whisper API transcription.")
            self._groq_client = Groq(api_key=key)
        return self._groq_client

    # -------------------------------------------------------------------------
    # Core transcription methods
    # -------------------------------------------------------------------------

    def transcribe(
        self,
        audio: Union[str, Path, bytes],
        word_timestamps: bool = True,
        language: Optional[str] = None,
        task: str = "transcribe",
        temperature: float = 0.0,
        initial_prompt: Optional[str] = None,
        vad_filter: bool = True,
        preprocess: bool = True,
    ) -> TranscriptionResult:
        """
        Transcribe an audio or video file to text with word-level timestamps.

        Args:
            audio: File path or raw audio bytes.
            word_timestamps: Whether to extract millisecond-accurate word boundaries.
            language: Optional ISO language code (e.g., 'en', 'es', 'fr').
            task: 'transcribe' or 'translate' (translate to English).
            temperature: Sampling temperature (0.0 for greedy deterministic).
            initial_prompt: Optional prompt text to steer vocabulary or spelling.
            vad_filter: Enable Voice Activity Detection filter to strip non-speech segments.
            preprocess: Resample and normalize audio to 16kHz mono WAV before transcription.

        Returns:
            TranscriptionResult object.
        """
        resolved_backend = self._resolve_backend()

        # Audio preprocessing
        preprocessed_path: Optional[Path] = None
        if preprocess or isinstance(audio, (bytes, bytearray)):
            preprocessed_path = preprocess_audio(audio, target_sr=16000, normalize=True)
            audio_path = preprocessed_path
        else:
            audio_path = Path(audio).resolve()
            if not audio_path.exists():
                raise FileNotFoundError(f"Audio file not found: {audio_path}")

        try:
            if resolved_backend == TranscriberBackend.FASTER_WHISPER:
                return self._transcribe_faster_whisper(
                    audio_path=str(audio_path),
                    word_timestamps=word_timestamps,
                    language=language,
                    task=task,
                    temperature=temperature,
                    initial_prompt=initial_prompt,
                    vad_filter=vad_filter,
                )
            elif resolved_backend == TranscriberBackend.OPENAI_WHISPER:
                return self._transcribe_openai_whisper(
                    audio_path=str(audio_path),
                    word_timestamps=word_timestamps,
                    language=language,
                    task=task,
                    temperature=temperature,
                    initial_prompt=initial_prompt,
                )
            elif resolved_backend == TranscriberBackend.OPENAI_API:
                return self._transcribe_openai_api(
                    audio_path=str(audio_path),
                    word_timestamps=word_timestamps,
                    language=language,
                    temperature=temperature,
                    prompt=initial_prompt,
                )
            elif resolved_backend == TranscriberBackend.GROQ_API:
                return self._transcribe_groq_api(
                    audio_path=str(audio_path),
                    language=language,
                    temperature=temperature,
                    prompt=initial_prompt,
                )
            else:
                raise ValueError(f"Unsupported transcription backend: {resolved_backend}")
        finally:
            if preprocessed_path and preprocessed_path.exists():
                try:
                    preprocessed_path.unlink()
                except OSError:
                    pass

    async def atranscribe(
        self,
        audio: Union[str, Path, bytes],
        word_timestamps: bool = True,
        language: Optional[str] = None,
        task: str = "transcribe",
        temperature: float = 0.0,
        initial_prompt: Optional[str] = None,
        vad_filter: bool = True,
        preprocess: bool = True,
    ) -> TranscriptionResult:
        """Asynchronous transcription running in thread pool executor."""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            None,
            lambda: self.transcribe(
                audio=audio,
                word_timestamps=word_timestamps,
                language=language,
                task=task,
                temperature=temperature,
                initial_prompt=initial_prompt,
                vad_filter=vad_filter,
                preprocess=preprocess,
            ),
        )

    # -------------------------------------------------------------------------
    # Backend Implementations
    # -------------------------------------------------------------------------

    def _transcribe_faster_whisper(
        self,
        audio_path: str,
        word_timestamps: bool,
        language: Optional[str],
        task: str,
        temperature: float,
        initial_prompt: Optional[str],
        vad_filter: bool,
    ) -> TranscriptionResult:
        model = self._load_faster_whisper()
        segments_gen, info = model.transcribe(
            audio_path,
            language=language,
            task=task,
            temperature=temperature,
            initial_prompt=initial_prompt,
            vad_filter=vad_filter,
            word_timestamps=word_timestamps,
        )

        segments: List[Segment] = []
        all_words: List[WordTimestamp] = []
        full_text_parts: List[str] = []

        for seg in segments_gen:
            full_text_parts.append(seg.text.strip())
            seg_words: List[WordTimestamp] = []
            if word_timestamps and hasattr(seg, "words") and seg.words:
                for w in seg.words:
                    wt = WordTimestamp(
                        word=w.word,
                        start=round(w.start, 3),
                        end=round(w.end, 3),
                        probability=round(w.probability, 4) if hasattr(w, "probability") else None,
                    )
                    seg_words.append(wt)
                    all_words.append(wt)

            segments.append(
                Segment(
                    id=seg.id,
                    seek=seg.seek,
                    start=round(seg.start, 3),
                    end=round(seg.end, 3),
                    text=seg.text.strip(),
                    tokens=seg.tokens if hasattr(seg, "tokens") else [],
                    temperature=getattr(seg, "temperature", temperature),
                    avg_logprob=round(getattr(seg, "avg_logprob", 0.0), 4),
                    compression_ratio=round(getattr(seg, "compression_ratio", 1.0), 3),
                    no_speech_prob=round(getattr(seg, "no_speech_prob", 0.0), 4),
                    words=seg_words,
                )
            )

        total_duration = round(info.duration, 3) if hasattr(info, "duration") else 0.0
        if total_duration == 0.0 and segments:
            total_duration = segments[-1].end

        return TranscriptionResult(
            text=" ".join(full_text_parts),
            language=info.language,
            language_probability=round(info.language_probability, 4),
            duration=total_duration,
            segments=segments,
            words=all_words,
            backend_used=TranscriberBackend.FASTER_WHISPER.value,
            model_name=self.model_size,
        )

    def _transcribe_openai_whisper(
        self,
        audio_path: str,
        word_timestamps: bool,
        language: Optional[str],
        task: str,
        temperature: float,
        initial_prompt: Optional[str],
    ) -> TranscriptionResult:
        model = self._load_openai_whisper()
        raw_result = model.transcribe(
            audio_path,
            language=language,
            task=task,
            temperature=temperature,
            initial_prompt=initial_prompt,
            word_timestamps=word_timestamps,
        )

        segments: List[Segment] = []
        all_words: List[WordTimestamp] = []

        for idx, seg in enumerate(raw_result.get("segments", [])):
            seg_words: List[WordTimestamp] = []
            if word_timestamps and "words" in seg:
                for w in seg["words"]:
                    wt = WordTimestamp(
                        word=w.get("word", "").strip(),
                        start=round(w.get("start", 0.0), 3),
                        end=round(w.get("end", 0.0), 3),
                        probability=round(w.get("probability", 1.0), 4) if "probability" in w else None,
                    )
                    seg_words.append(wt)
                    all_words.append(wt)

            segments.append(
                Segment(
                    id=idx + 1,
                    seek=seg.get("seek", 0),
                    start=round(seg.get("start", 0.0), 3),
                    end=round(seg.get("end", 0.0), 3),
                    text=seg.get("text", "").strip(),
                    tokens=seg.get("tokens", []),
                    temperature=seg.get("temperature", temperature),
                    avg_logprob=round(seg.get("avg_logprob", 0.0), 4),
                    compression_ratio=round(seg.get("compression_ratio", 1.0), 3),
                    no_speech_prob=round(seg.get("no_speech_prob", 0.0), 4),
                    words=seg_words,
                )
            )

        duration = segments[-1].end if segments else 0.0
        return TranscriptionResult(
            text=raw_result.get("text", "").strip(),
            language=raw_result.get("language", language or "en"),
            language_probability=1.0,
            duration=duration,
            segments=segments,
            words=all_words,
            backend_used=TranscriberBackend.OPENAI_WHISPER.value,
            model_name=self.model_size,
        )

    def _transcribe_openai_api(
        self,
        audio_path: str,
        word_timestamps: bool,
        language: Optional[str],
        temperature: float,
        prompt: Optional[str],
    ) -> TranscriptionResult:
        client = self._load_openai_client()

        with open(audio_path, "rb") as f:
            params: Dict[str, Any] = {
                "model": "whisper-1",
                "file": f,
                "response_format": "verbose_json",
                "temperature": temperature,
            }
            if language:
                params["language"] = language
            if prompt:
                params["prompt"] = prompt
            if word_timestamps:
                params["timestamp_granularities"] = ["word", "segment"]

            response = client.audio.transcriptions.create(**params)

        res_dict = response.model_dump() if hasattr(response, "model_dump") else response
        raw_words = res_dict.get("words", [])
        raw_segments = res_dict.get("segments", [])

        all_words: List[WordTimestamp] = [
            WordTimestamp(
                word=w.get("word", "").strip(),
                start=round(w.get("start", 0.0), 3),
                end=round(w.get("end", 0.0), 3),
            )
            for w in raw_words
        ]

        segments: List[Segment] = []
        for idx, s in enumerate(raw_segments):
            seg_start = round(s.get("start", 0.0), 3)
            seg_end = round(s.get("end", 0.0), 3)
            matching_words = [w for w in all_words if seg_start <= w.start <= seg_end]
            segments.append(
                Segment(
                    id=idx + 1,
                    seek=s.get("seek", 0),
                    start=seg_start,
                    end=seg_end,
                    text=s.get("text", "").strip(),
                    avg_logprob=round(s.get("avg_logprob", 0.0), 4),
                    no_speech_prob=round(s.get("no_speech_prob", 0.0), 4),
                    words=matching_words,
                )
            )

        duration = round(float(res_dict.get("duration", segments[-1].end if segments else 0.0)), 3)
        return TranscriptionResult(
            text=res_dict.get("text", "").strip(),
            language=res_dict.get("language", language or "en"),
            language_probability=1.0,
            duration=duration,
            segments=segments,
            words=all_words,
            backend_used=TranscriberBackend.OPENAI_API.value,
            model_name="whisper-1",
        )

    def _transcribe_groq_api(
        self,
        audio_path: str,
        language: Optional[str],
        temperature: float,
        prompt: Optional[str],
    ) -> TranscriptionResult:
        client = self._load_groq_client()

        with open(audio_path, "rb") as f:
            params: Dict[str, Any] = {
                "model": "whisper-large-v3",
                "file": f,
                "response_format": "verbose_json",
                "temperature": temperature,
            }
            if language:
                params["language"] = language
            if prompt:
                params["prompt"] = prompt

            response = client.audio.transcriptions.create(**params)

        res_dict = response.model_dump() if hasattr(response, "model_dump") else response
        raw_segments = res_dict.get("segments", [])
        segments: List[Segment] = []
        for idx, s in enumerate(raw_segments):
            segments.append(
                Segment(
                    id=idx + 1,
                    seek=s.get("seek", 0),
                    start=round(s.get("start", 0.0), 3),
                    end=round(s.get("end", 0.0), 3),
                    text=s.get("text", "").strip(),
                )
            )

        duration = round(float(res_dict.get("duration", segments[-1].end if segments else 0.0)), 3)
        return TranscriptionResult(
            text=res_dict.get("text", "").strip(),
            language=res_dict.get("language", language or "en"),
            language_probability=1.0,
            duration=duration,
            segments=segments,
            words=[],
            backend_used=TranscriberBackend.GROQ_API.value,
            model_name="whisper-large-v3",
        )

    # -------------------------------------------------------------------------
    # Language Detection
    # -------------------------------------------------------------------------

    def detect_language(
        self,
        audio: Union[str, Path, bytes],
        preprocess: bool = True,
    ) -> LanguageDetectionResult:
        """
        Detect spoken language and probability distribution.
        Fast detection analyzing the initial 30 seconds of audio.
        """
        resolved_backend = self._resolve_backend()

        preprocessed_path: Optional[Path] = None
        if preprocess or isinstance(audio, (bytes, bytearray)):
            preprocessed_path = preprocess_audio(audio, target_sr=16000, normalize=True)
            audio_path = preprocessed_path
        else:
            audio_path = Path(audio).resolve()

        try:
            if resolved_backend == TranscriberBackend.FASTER_WHISPER:
                model = self._load_faster_whisper()
                # faster-whisper detect_language
                import faster_whisper.audio as fwa

                waveform = fwa.decode_audio(str(audio_path))
                # Take first 30 seconds
                waveform = waveform[: 16000 * 30]
                features = model.feature_extractor(waveform)
                segment = features[:, : model.feature_extractor.nb_max_frames]
                lang_logits = model.model.detect_language(segment)
                probs = {}
                for lang_id, prob in lang_logits[0]:
                    lang_code = model.hf_tokenizer.tokenizer.decode([lang_id]).strip("[]")
                    probs[lang_code] = round(float(prob), 4)

                top_lang = max(probs, key=probs.get) if probs else "en"
                top_prob = probs.get(top_lang, 1.0)
                return LanguageDetectionResult(
                    language=top_lang,
                    probability=top_prob,
                    all_probabilities=probs,
                )

            elif resolved_backend == TranscriberBackend.OPENAI_WHISPER:
                import whisper

                model = self._load_openai_whisper()
                audio_np = whisper.load_audio(str(audio_path))
                audio_np = whisper.pad_or_trim(audio_np)
                mel = whisper.log_mel_spectrogram(audio_np).to(model.device)
                _, probs = model.detect_language(mel)
                top_lang = max(probs, key=probs.get)
                all_probs = {k: round(float(v), 4) for k, v in probs.items()}
                return LanguageDetectionResult(
                    language=top_lang,
                    probability=all_probs.get(top_lang, 1.0),
                    all_probabilities=all_probs,
                )

            else:
                # Transcribe first small chunk with API
                res = self.transcribe(audio_path, preprocess=False)
                return LanguageDetectionResult(
                    language=res.language,
                    probability=res.language_probability,
                    all_probabilities={res.language: res.language_probability},
                )
        finally:
            if preprocessed_path and preprocessed_path.exists():
                try:
                    preprocessed_path.unlink()
                except OSError:
                    pass

    # -------------------------------------------------------------------------
    # Batch Transcription
    # -------------------------------------------------------------------------

    def transcribe_batch(
        self,
        audio_files: Sequence[Union[str, Path]],
        max_workers: int = 4,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
        **kwargs,
    ) -> List[TranscriptionResult]:
        """
        Transcribe a collection of audio files concurrently.

        Args:
            audio_files: Sequence of file paths.
            max_workers: Thread worker pool concurrency limit.
            progress_callback: Optional callback(current, total, filename).
            kwargs: Parameters forwarded to transcribe().

        Returns:
            List of TranscriptionResults in original input order.
        """
        total = len(audio_files)
        results: List[Optional[TranscriptionResult]] = [None] * total

        def _worker(index: int, path: Union[str, Path]) -> Tuple[int, TranscriptionResult]:
            res = self.transcribe(path, **kwargs)
            return index, res

        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_map = {
                executor.submit(_worker, idx, path): (idx, path)
                for idx, path in enumerate(audio_files)
            }
            completed = 0
            for future in concurrent.futures.as_completed(future_map):
                idx, path = future_map[future]
                completed += 1
                try:
                    out_idx, result = future.result()
                    results[out_idx] = result
                except Exception as e:
                    logger.error(f"Error transcribing file {path}: {e}")
                    results[idx] = TranscriptionResult(
                        text="",
                        language="unknown",
                        segments=[],
                        words=[],
                        backend_used=str(self.backend),
                    )

                if progress_callback:
                    progress_callback(completed, total, str(path))

        return [r for r in results if r is not None]

    async def atranscribe_batch(
        self,
        audio_files: Sequence[Union[str, Path]],
        max_workers: int = 4,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
        **kwargs,
    ) -> List[TranscriptionResult]:
        """Async batch transcription running in background thread pool."""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            None,
            lambda: self.transcribe_batch(
                audio_files=audio_files,
                max_workers=max_workers,
                progress_callback=progress_callback,
                **kwargs,
            ),
        )


# Singleton transcriber instance
_default_transcriber: Optional[WhisperTranscriber] = None


def get_transcriber(
    model_size: str = "base",
    backend: Union[str, TranscriberBackend] = TranscriberBackend.AUTO,
) -> WhisperTranscriber:
    """Retrieve or initialize singleton WhisperTranscriber instance."""
    global _default_transcriber
    if _default_transcriber is None:
        _default_transcriber = WhisperTranscriber(model_size=model_size, backend=backend)
    return _default_transcriber


def transcribe(
    audio: Union[str, Path, bytes],
    word_timestamps: bool = True,
    language: Optional[str] = None,
    model_size: str = "base",
    backend: Union[str, TranscriberBackend] = TranscriberBackend.AUTO,
) -> TranscriptionResult:
    """Convenience functional interface to transcribe an audio/video file."""
    transcriber = WhisperTranscriber(model_size=model_size, backend=backend)
    return transcriber.transcribe(audio, word_timestamps=word_timestamps, language=language)


def transcribe_to_srt(
    audio: Union[str, Path, bytes],
    output_srt_path: Union[str, Path],
    max_words_per_line: Optional[int] = 7,
    model_size: str = "base",
) -> str:
    """Transcribe audio and write formatted SRT file directly to disk."""
    res = transcribe(audio, word_timestamps=True, model_size=model_size)
    return res.save_subtitles(
        output_path=output_srt_path,
        format=SubtitleFormat.SRT,
        max_words_per_line=max_words_per_line,
    )
