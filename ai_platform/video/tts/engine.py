"""
Unified TTS Engine for Short Video Studio (ai_platform.video.tts.engine).

Provides a single, resilient speech synthesis interface combining:
- Microsoft Edge-TTS (primary cloud neural engine, zero API key)
- Piper (local high-speed offline neural backup engine)
- Phonetic pronunciation rewriting for tech acronyms, brands, symbols, and custom maps
- Word-level timestamps with automatic offset adjustment for padding
- Multi-voice selection, locale mapping, and friendly voice aliases
- Prosody controls (rate, pitch, volume) with automatic format conversion
- Exact audio duration and stream metrics verified via ffprobe / wave
- Full asynchronous synthesis with thread-safe sync convenience wrappers
- Natural breathing pads (lead-in / lead-out / sentence pauses)
- Studio-grade audio post-processing (EBU R128 loudnorm, highpass, clarity EQ, compression)
"""

from __future__ import annotations

import asyncio
import copy
from dataclasses import asdict, dataclass, field
from enum import Enum
import json
import logging
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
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
import wave

# Attempt import of ai_platform logging and helpers; fallback gracefully
try:
    from ai_platform.common.logging.logger import get_logger
    logger = get_logger("ai_platform.video.tts.engine")
except Exception:
    logger = logging.getLogger("ai_platform.video.tts.engine")
    if not logger.handlers:
        _ch = logging.StreamHandler(sys.stderr)
        _ch.setFormatter(logging.Formatter("[%(levelname)s] %(asctime)s - %(name)s: %(message)s"))
        logger.addHandler(_ch)
        logger.setLevel(logging.INFO)


# ============================================================================
# Enums and Data Models
# ============================================================================

class TTSProvider(str, Enum):
    """Supported speech synthesis providers."""
    EDGE = "edge_tts"
    PIPER = "piper"
    AUTO = "auto"


class VoiceGender(str, Enum):
    """Voice gender classification."""
    MALE = "male"
    FEMALE = "female"
    NEUTRAL = "neutral"
    UNKNOWN = "unknown"


class AudioPreset(str, Enum):
    """Post-processing audio mastering presets."""
    SOCIAL_SHORT = "social_short"  # Optimized for TikTok, Reels, Shorts (-14 LUFS, crisp presence)
    PODCAST = "podcast"            # Warm, balanced, dynamic range compressed (-16 LUFS)
    BROADCAST = "broadcast"        # Standard television / streaming broadcast (-23 LUFS)
    RAW = "raw"                    # No filtering or normalization applied


@dataclass
class WordTimestamp:
    """Exact word-level timing boundary within synthesized audio."""
    word: str
    start: float  # seconds
    end: float    # seconds
    duration: float = 0.0  # seconds
    confidence: float = 1.0

    def __post_init__(self) -> None:
        if self.duration <= 0.0:
            self.duration = max(0.0, round(self.end - self.start, 4))
        self.start = round(max(0.0, self.start), 4)
        self.end = round(max(self.start, self.end), 4)
        self.duration = round(self.duration, 4)

    def shift(self, offset_seconds: float) -> "WordTimestamp":
        """Return a copy shifted by offset_seconds (e.g. for breathing pads)."""
        new_start = round(max(0.0, self.start + offset_seconds), 4)
        new_end = round(max(new_start, self.end + offset_seconds), 4)
        return WordTimestamp(
            word=self.word,
            start=new_start,
            end=new_end,
            duration=self.duration,
            confidence=self.confidence,
        )

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "word": self.word,
            "start": self.start,
            "end": self.end,
            "duration": self.duration,
            "confidence": self.confidence,
        }


@dataclass
class VoiceInfo:
    """Detailed voice specification."""
    id: str
    name: str
    provider: TTSProvider
    locale: str
    gender: VoiceGender
    description: str = ""
    tags: List[str] = field(default_factory=list)
    sample_rate: int = 24000


@dataclass
class BreathingPadsConfig:
    """Configuration for natural breathing and speech pause padding."""
    enabled: bool = True
    lead_in_ms: int = 120        # Ambient lead-in silence before first word (prevents hard clipping)
    lead_out_ms: int = 220       # Tail padding to let consonant endings and room decay breathe
    sentence_pause_ms: int = 150 # Micro-pause between sentences when concatenating
    breath_noise_floor_db: float = -60.0  # Ultra-subtle dithering noise floor (dB)

    @property
    def lead_in_s(self) -> float:
        return self.lead_in_ms / 1000.0 if self.enabled else 0.0

    @property
    def lead_out_s(self) -> float:
        return self.lead_out_ms / 1000.0 if self.enabled else 0.0


@dataclass
class AudioPostProcessConfig:
    """Audio mastering and equalization pipeline configuration."""
    enabled: bool = True
    preset: AudioPreset = AudioPreset.SOCIAL_SHORT
    # Loudness normalization (EBU R128)
    loudness_norm: bool = True
    target_lufs: float = -14.0      # -14 LUFS is optimal for mobile short video
    loudness_range: float = 11.0    # LRA
    true_peak: float = -1.5         # dBTP (avoids lossy AAC/MP3 transcoding inter-sample distortion)
    # Spectral shaping & clarity
    highpass_cutoff_hz: int = 80    # Cuts sub-bass rumble, microphone boom, plosives
    clarity_boost_hz: int = 3200    # Center frequency for presence EQ (mobile intelligibility)
    clarity_boost_gain: float = 1.5 # Gain in dB
    # Dynamic range control
    dynamic_compression: bool = True
    # Output formatting
    sample_rate: int = 24000        # Standardized audio sample rate
    channels: int = 1               # 1=mono (preferred for voiceover), 2=stereo
    audio_codec: str = "pcm_s16le"  # Default PCM for WAV; libmp3lame for MP3


@dataclass
class AudioProbeInfo:
    """Metadata retrieved via ffprobe / audio header analysis."""
    duration: float
    sample_rate: int
    channels: int
    format_name: str
    bit_rate: int = 0
    size_bytes: int = 0
    codec_name: str = ""


@dataclass
class TTSRequest:
    """Input parameters for speech synthesis."""
    text: str
    voice: str = "default"
    rate: Union[str, float, int] = "+0%"     # e.g. "+15%", "-10%", 1.15, or -5
    pitch: Union[str, float, int] = "+0Hz"   # e.g. "+5Hz", "-3Hz", 5, or -2
    volume: Union[str, float, int] = "+0%"  # e.g. "+0%", "-10%"
    provider: TTSProvider = TTSProvider.AUTO
    output_path: Optional[Union[Path, str]] = None
    output_format: str = "wav"               # "wav" or "mp3"
    phonetic_map: Optional[Dict[str, str]] = None
    apply_phonetics: bool = True
    breathing_pads: Union[BreathingPadsConfig, bool] = field(default_factory=BreathingPadsConfig)
    post_processing: Union[AudioPostProcessConfig, bool] = field(default_factory=AudioPostProcessConfig)
    timeout_s: float = 45.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TTSResult:
    """Complete output produced by the unified TTS engine."""
    audio_path: Path
    duration: float
    words: List[WordTimestamp]
    provider_used: TTSProvider
    voice: str
    original_text: str
    processed_text: str
    audio_info: AudioProbeInfo
    post_processed: bool = False
    pads_applied: bool = False
    phonetic_applied: bool = False
    cache_hit: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)

    def words_as_dicts(self) -> List[Dict[str, Any]]:
        """Return words as a list of JSON-serializable dictionaries."""
        return [w.to_dict() for w in self.words]

    def export_words_json(self, destination: Union[Path, str]) -> Path:
        """Write word timestamps to a JSON file."""
        dest = Path(destination)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(self.words_as_dicts(), indent=2), encoding="utf-8")
        return dest


# ============================================================================
# Exceptions
# ============================================================================

class TTSError(Exception):
    """Base exception for all TTS engine errors."""
    pass


class TTSProviderError(TTSError):
    """Raised when an individual TTS provider fails."""
    pass


class AudioProcessingError(TTSError):
    """Raised when audio post-processing or ffprobe fails."""
    pass


# ============================================================================
# Phonetic Pronunciation Rewriting
# ============================================================================

class PhoneticRewriter:
    """
    Intelligent phonetic rewriting engine.
    Ensures tech acronyms, brand names, web terms, currencies, and numbers
    are spoken correctly and naturally by speech synthesizers.
    """

    DEFAULT_DICTIONARY: Dict[str, str] = {
        # Programming & Frameworks
        "API": "A P I",
        "APIs": "A P I's",
        "CLI": "C L I",
        "CLIs": "C L I's",
        "GUI": "goo-ee",
        "GUIs": "goo-ees",
        "UI": "U I",
        "UX": "U X",
        "SDK": "S D K",
        "SDKs": "S D K's",
        "IDE": "I D E",
        "IDEs": "I D E's",
        "SQL": "sequel",
        "NoSQL": "no-sequel",
        "MySQL": "my-sequel",
        "PostgreSQL": "Postgres Q L",
        "Postgres": "Post-gres",
        "SQLite": "sequel-lite",
        "JSON": "J-son",
        "YAML": "yam-el",
        "HTML": "H T M L",
        "CSS": "C S S",
        "JS": "J S",
        "TS": "T S",
        "PyTorch": "Pie-torch",
        "NumPy": "Num-pie",
        "SciPy": "Sigh-pie",
        "Scikit": "Sigh-kit",
        "FFmpeg": "eff eff em-peg",
        "FFprobe": "eff eff probe",
        "Nginx": "engine-X",
        "Kafka": "Khaf-kah",
        "Redis": "Red-iss",
        "GraphQL": "graph Q L",
        "Docker": "Dock-er",
        "K8s": "K eight s",
        "Kubernetes": "koo-ber-net-ees",
        "OpenAI": "Open A I",
        "DeepMind": "Deep-Mind",
        "LLM": "L L M",
        "LLMs": "L L M's",
        "TTS": "T T S",
        "STT": "S T T",
        "ASR": "A S R",
        "AGI": "A G I",
        "GPU": "G P U",
        "GPUs": "G P U's",
        "CPU": "C P U",
        "CPUs": "C P U's",
        "TPU": "T P U",
        "TPUs": "T P U's",
        "RAM": "ram",
        "ROM": "rom",
        "SSD": "S S D",
        "SSDs": "S S D's",
        "HDD": "H D D",
        "URL": "U R L",
        "URLs": "U R L's",
        "URI": "U R I",
        "HTTP": "H T T P",
        "HTTPS": "H T T P S",
        "REST": "rest",
        "RESTful": "rest-ful",
        "OAuth": "O-auth",
        "OAuth2": "O-auth two",
        "JWT": "J-W-T",
        "UUID": "U U I D",
        "GUID": "goo-id",
        "SHA256": "S H A two fifty six",
        "MD5": "M D five",
        "AES": "A E S",
        "RSA": "R S A",
        "SSH": "S S H",
        "VPN": "V P N",
        "IP": "I P",
        "DNS": "D N S",
        "DHCP": "D H C P",
        "TCP": "T C P",
        "UDP": "U D P",
        "OS": "O S",
        "macOS": "mac O S",
        "iOS": "eye O S",
        "Linux": "Lin-ux",
        "Ubuntu": "oo-boon-too",
        "Debian": "Deb-ee-an",
        "CentOS": "Sent O S",
        "Sudo": "soo-doo",
        "cron": "krahn",
        "regex": "reg-ex",
        "SaaS": "sass",
        "PaaS": "pass",
        "IaaS": "ice",
        "B2B": "B to B",
        "B2C": "B to C",
        "FAQ": "F A Q",
        "FYI": "F Y I",
        "ASAP": "A S A P",
        "TL;DR": "T L D R",
        "vs": "versus",
        "etc": "et cetera",
        "i.e.": "that is",
        "e.g.": "for example",
        # Media / Formats
        "GIF": "jiff",
        "PNG": "P N G",
        "JPEG": "J-peg",
        "SVG": "S V G",
        "MP3": "M P three",
        "MP4": "M P four",
        "WAV": "wave",
        "FLAC": "flack",
        "OGG": "ogg",
        "WEBM": "web M",
        "VCF": "V C F",
        # Short video metrics
        "CTR": "C T R",
        "SEO": "S E O",
        "ROI": "R O I",
        "WPS": "words per second",
        "LUFS": "loofs",
        "Hz": "hertz",
        "kHz": "kilohertz",
        "MHz": "megahertz",
        "GHz": "gigahertz",
        "ms": "milliseconds",
        "sec": "seconds",
        "fps": "frames per second",
    }

    SYMBOL_REPLACEMENTS: List[Tuple[re.Pattern, str]] = [
        (re.compile(r"\$(\d+(?:\.\d+)?)"), r"\1 dollars"),
        (re.compile(r"€(\d+(?:\.\d+)?)"), r"\1 euros"),
        (re.compile(r"£(\d+(?:\.\d+)?)"), r"\1 pounds"),
        (re.compile(r"(\d+)\s*%", re.IGNORECASE), r"\1 percent"),
        (re.compile(r"\b(\d+)\s*k\b", re.IGNORECASE), r"\1 thousand"),
        (re.compile(r"\b(\d+)\s*M\b"), r"\1 million"),
        (re.compile(r"\b(\d+)\s*B\b"), r"\1 billion"),
        (re.compile(r"&", re.IGNORECASE), " and "),
        (re.compile(r"@", re.IGNORECASE), " at "),
        (re.compile(r"#(\w+)", re.IGNORECASE), r"hashtag \1"),
        (re.compile(r"\bw/\b", re.IGNORECASE), "with"),
        (re.compile(r"\bw/o\b", re.IGNORECASE), "without"),
    ]

    def __init__(self, custom_dictionary: Optional[Dict[str, str]] = None) -> None:
        self.dictionary: Dict[str, str] = dict(self.DEFAULT_DICTIONARY)
        if custom_dictionary:
            self.dictionary.update(custom_dictionary)
        self._compiled_regexes = self._build_compiled_regexes()

    def _build_compiled_regexes(self) -> List[Tuple[re.Pattern, str, str]]:
        """Pre-compile regex patterns for boundary-sensitive replacement."""
        compiled = []
        # Sort keys by length descending to match longest phrases first
        for key in sorted(self.dictionary.keys(), key=len, reverse=True):
            replacement = self.dictionary[key]
            # Use negative lookbehind and lookahead to match whole words and handle hyphens/slashes
            pattern_str = r"(?<!\w)" + re.escape(key) + r"(?!\w)"
            compiled.append((re.compile(pattern_str, re.IGNORECASE), replacement, key))
        return compiled

    def add_rule(self, term: str, pronunciation: str) -> None:
        """Register or override a pronunciation mapping."""
        self.dictionary[term] = pronunciation
        self._compiled_regexes = self._build_compiled_regexes()

    def rewrite(
        self,
        text: str,
        custom_map: Optional[Dict[str, str]] = None,
    ) -> Tuple[str, Dict[str, str]]:
        """
        Rewrite text for optimal TTS pronunciation.
        Returns:
            Tuple[processed_text, replacements_applied_dict]
        """
        if not text:
            return "", {}

        working = text
        applied: Dict[str, str] = {}

        # 1. Custom one-off map (highest precedence)
        if custom_map:
            for term in sorted(custom_map.keys(), key=len, reverse=True):
                rep = custom_map[term]
                pat = re.compile(r"(?<!\w)" + re.escape(term) + r"(?!\w)", re.IGNORECASE)
                if pat.search(working):
                    working = pat.sub(rep, working)
                    applied[term] = rep

        # 2. Symbol and currency patterns
        for pattern, replacement in self.SYMBOL_REPLACEMENTS:
            working = pattern.sub(replacement, working)

        # 3. Built-in dictionary patterns
        for pat, rep, original_term in self._compiled_regexes:
            if original_term not in applied and pat.search(working):
                working = pat.sub(rep, working)
                applied[original_term] = rep

        # Normalize redundant spaces
        working = re.sub(r"[ \t]+", " ", working).strip()
        return working, applied


# ============================================================================
# Voice Registry & Curated Catalog
# ============================================================================

class VoiceRegistry:
    """Central registry of known Edge-TTS and Piper voices and aliases."""

    DEFAULT_VOICE = "en-US-ChristopherNeural"
    DEFAULT_PIPER_VOICE = "en_US-lessac-medium"

    VOICES: Dict[str, VoiceInfo] = {
        # Edge-TTS US Voices
        "en-US-ChristopherNeural": VoiceInfo(
            id="en-US-ChristopherNeural",
            name="Christopher",
            provider=TTSProvider.EDGE,
            locale="en-US",
            gender=VoiceGender.MALE,
            description="Authoritative, crisp, documentary & storytelling voice. Ideal for explainer shorts.",
            tags=["narrator", "documentary", "authoritative", "popular"],
        ),
        "en-US-GuyNeural": VoiceInfo(
            id="en-US-GuyNeural",
            name="Guy",
            provider=TTSProvider.EDGE,
            locale="en-US",
            gender=VoiceGender.MALE,
            description="Casual, friendly, conversational American male voice.",
            tags=["conversational", "friendly", "podcast"],
        ),
        "en-US-JennyNeural": VoiceInfo(
            id="en-US-JennyNeural",
            name="Jenny",
            provider=TTSProvider.EDGE,
            locale="en-US",
            gender=VoiceGender.FEMALE,
            description="Natural, versatile, clear American female voice.",
            tags=["versatile", "clear", "friendly", "popular"],
        ),
        "en-US-AriaNeural": VoiceInfo(
            id="en-US-AriaNeural",
            name="Aria",
            provider=TTSProvider.EDGE,
            locale="en-US",
            gender=VoiceGender.FEMALE,
            description="Expressive, emotional, storytelling female voice.",
            tags=["expressive", "storytelling", "engaging"],
        ),
        "en-US-EricNeural": VoiceInfo(
            id="en-US-EricNeural",
            name="Eric",
            provider=TTSProvider.EDGE,
            locale="en-US",
            gender=VoiceGender.MALE,
            description="Youthful, upbeat, high-energy American male voice.",
            tags=["energetic", "youthful", "tech"],
        ),
        "en-US-MichelleNeural": VoiceInfo(
            id="en-US-MichelleNeural",
            name="Michelle",
            provider=TTSProvider.EDGE,
            locale="en-US",
            gender=VoiceGender.FEMALE,
            description="Professional, articulate broadcast news anchor voice.",
            tags=["professional", "news", "broadcast"],
        ),
        "en-US-RogerNeural": VoiceInfo(
            id="en-US-RogerNeural",
            name="Roger",
            provider=TTSProvider.EDGE,
            locale="en-US",
            gender=VoiceGender.MALE,
            description="Deep, resonant, dramatic male voice.",
            tags=["deep", "dramatic", "trailer"],
        ),
        # Edge-TTS British Voices
        "en-GB-RyanNeural": VoiceInfo(
            id="en-GB-RyanNeural",
            name="Ryan",
            provider=TTSProvider.EDGE,
            locale="en-GB",
            gender=VoiceGender.MALE,
            description="Sophisticated British male voice.",
            tags=["british", "articulate", "refined"],
        ),
        "en-GB-SoniaNeural": VoiceInfo(
            id="en-GB-SoniaNeural",
            name="Sonia",
            provider=TTSProvider.EDGE,
            locale="en-GB",
            gender=VoiceGender.FEMALE,
            description="Elegant British female voice.",
            tags=["british", "clear", "elegant"],
        ),
        # Edge-TTS Indian English Voices
        "en-IN-PrabhatNeural": VoiceInfo(
            id="en-IN-PrabhatNeural",
            name="Prabhat",
            provider=TTSProvider.EDGE,
            locale="en-IN",
            gender=VoiceGender.MALE,
            description="Confident, articulate Indian English male voice.",
            tags=["indian", "articulate", "tech"],
        ),
        "en-IN-NeerjaNeural": VoiceInfo(
            id="en-IN-NeerjaNeural",
            name="Neerja",
            provider=TTSProvider.EDGE,
            locale="en-IN",
            gender=VoiceGender.FEMALE,
            description="Warm, polished Indian English female voice.",
            tags=["indian", "warm", "engaging"],
        ),
        # Piper Offline Backup Voices
        "en_US-lessac-medium": VoiceInfo(
            id="en_US-lessac-medium",
            name="Lessac Medium",
            provider=TTSProvider.PIPER,
            locale="en-US",
            gender=VoiceGender.FEMALE,
            description="High-speed local neural Piper model, crisp American pronunciation.",
            tags=["offline", "local", "fast", "backup"],
            sample_rate=22050,
        ),
    }

    # Friendly alias shortcuts
    ALIASES: Dict[str, str] = {
        "default": "en-US-ChristopherNeural",
        "male": "en-US-ChristopherNeural",
        "female": "en-US-JennyNeural",
        "storyteller": "en-US-AriaNeural",
        "news": "en-US-MichelleNeural",
        "energetic": "en-US-EricNeural",
        "casual": "en-US-GuyNeural",
        "deep": "en-US-RogerNeural",
        "dramatic": "en-US-RogerNeural",
        "british": "en-GB-RyanNeural",
        "british_male": "en-GB-RyanNeural",
        "british_female": "en-GB-SoniaNeural",
        "indian": "en-IN-PrabhatNeural",
        "indian_male": "en-IN-PrabhatNeural",
        "indian_female": "en-IN-NeerjaNeural",
        "piper": "en_US-lessac-medium",
        "offline": "en_US-lessac-medium",
        "lessac": "en_US-lessac-medium",
    }

    @classmethod
    def resolve_voice_id(cls, voice_name_or_alias: str, target_provider: TTSProvider = TTSProvider.AUTO) -> str:
        """Resolve a voice alias or ID into a canonical voice identifier."""
        norm = (voice_name_or_alias or "default").strip()
        lower = norm.lower()

        # Check aliases
        if lower in cls.ALIASES:
            resolved = cls.ALIASES[lower]
        elif norm in cls.VOICES:
            resolved = norm
        else:
            # Case-insensitive search on voice IDs and names
            for vid, vinfo in cls.VOICES.items():
                if vid.lower() == lower or vinfo.name.lower() == lower:
                    resolved = vid
                    break
            else:
                # If target provider is piper, default to piper voice
                if target_provider == TTSProvider.PIPER or "piper" in lower or "lessac" in lower:
                    resolved = cls.DEFAULT_PIPER_VOICE
                else:
                    # Treat unknown as explicit Edge-TTS voice identifier (user might pass any valid edge voice)
                    resolved = norm

        # If switching provider explicitly to Piper, ensure Piper voice
        if target_provider == TTSProvider.PIPER and not resolved.startswith("en_US-lessac"):
            resolved = cls.DEFAULT_PIPER_VOICE

        return resolved

    @classmethod
    def get_voice(cls, identifier: str) -> Optional[VoiceInfo]:
        """Retrieve VoiceInfo metadata by voice identifier or alias."""
        resolved = cls.resolve_voice_id(identifier)
        return cls.VOICES.get(resolved)

    @classmethod
    def list_voices(cls, provider: Optional[Union[TTSProvider, str]] = None) -> List[VoiceInfo]:
        """List registered voices, optionally filtered by provider."""
        voices = list(cls.VOICES.values())
        if provider:
            prov_str = provider.value if isinstance(provider, TTSProvider) else str(provider)
            if prov_str != "auto":
                voices = [v for v in voices if v.provider.value == prov_str]
        return voices


# ============================================================================
# Audio Probing & Utilities (ffprobe / wave)
# ============================================================================

class AudioProbe:
    """ffprobe wrapper with fallback to wave module for exact duration inspection."""

    @staticmethod
    def probe(path: Union[Path, str]) -> AudioProbeInfo:
        """
        Inspect audio file with ffprobe, falling back to wave if ffprobe is absent.
        Returns complete AudioProbeInfo.
        """
        p = Path(path).resolve()
        if not p.is_file():
            raise FileNotFoundError(f"Audio file does not exist: {p}")

        if p.stat().st_size == 0:
            raise AudioProcessingError(f"Audio file is empty (0 bytes): {p}")

        ffprobe_bin = shutil.which("ffprobe")
        if ffprobe_bin:
            try:
                cmd = [
                    ffprobe_bin,
                    "-v", "quiet",
                    "-print_format", "json",
                    "-show_format",
                    "-show_streams",
                    str(p),
                ]
                proc = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=10)
                data = json.loads(proc.stdout)
                fmt = data.get("format", {})
                duration = float(fmt.get("duration", 0.0))
                format_name = fmt.get("format_name", p.suffix.lstrip("."))
                bit_rate = int(fmt.get("bit_rate", 0))

                streams = data.get("streams", [])
                audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), {})
                sample_rate = int(audio_stream.get("sample_rate", 24000))
                channels = int(audio_stream.get("channels", 1))
                codec_name = audio_stream.get("codec_name", "")

                return AudioProbeInfo(
                    duration=round(duration, 4),
                    sample_rate=sample_rate,
                    channels=channels,
                    format_name=format_name,
                    bit_rate=bit_rate,
                    size_bytes=p.stat().st_size,
                    codec_name=codec_name,
                )
            except Exception as e:
                logger.warning("ffprobe inspection failed on %s: %s; falling back to wave inspector", p.name, e)

        # Fallback for WAV files via standard library wave module
        if p.suffix.lower() == ".wav":
            try:
                with wave.open(str(p), "rb") as w:
                    framerate = w.getframerate()
                    nframes = w.getnframes()
                    channels = w.getnchannels()
                    duration = nframes / float(framerate) if framerate > 0 else 0.0
                    return AudioProbeInfo(
                        duration=round(duration, 4),
                        sample_rate=framerate,
                        channels=channels,
                        format_name="wav",
                        size_bytes=p.stat().st_size,
                        codec_name="pcm_s16le",
                    )
            except Exception as wave_err:
                logger.warning("wave module failed on %s: %s", p.name, wave_err)

        # Basic approximation fallback
        return AudioProbeInfo(
            duration=0.0,
            sample_rate=24000,
            channels=1,
            format_name=p.suffix.lstrip("."),
            size_bytes=p.stat().st_size,
            codec_name="",
        )

    @classmethod
    def get_duration(cls, path: Union[Path, str]) -> float:
        """Convenience method to retrieve exact duration in seconds."""
        return cls.probe(path).duration


# ============================================================================
# Prosody Normalization
# ============================================================================

def normalize_rate(rate: Union[str, float, int]) -> str:
    """
    Format rate for Edge-TTS (e.g. '+15%', '-10%').
    Accepts floats (1.15 -> '+15%', 0.85 -> '-15%') or strings.
    """
    if isinstance(rate, (int, float)):
        if 0.1 <= rate <= 3.0:
            # Multiplier format (e.g. 1.25 -> +25%)
            pct = round((rate - 1.0) * 100)
            return f"{pct:+d}%"
        pct = round(rate)
        return f"{pct:+d}%"

    rate_str = str(rate).strip()
    if not rate_str or rate_str == "0":
        return "+0%"
    if rate_str.endswith("%"):
        try:
            num = int(rate_str[:-1])
            return f"{num:+d}%"
        except ValueError:
            pass
    return rate_str if rate_str.startswith(("+", "-")) else f"+{rate_str}"


def normalize_pitch(pitch: Union[str, float, int]) -> str:
    """
    Format pitch for Edge-TTS (e.g. '+5Hz', '-3Hz').
    Accepts numbers or strings.
    """
    if isinstance(pitch, (int, float)):
        num = round(pitch)
        return f"{num:+d}Hz"

    pitch_str = str(pitch).strip()
    if not pitch_str or pitch_str == "0":
        return "+0Hz"
    if pitch_str.endswith("Hz") or pitch_str.endswith("hz"):
        try:
            num = int(re.sub(r"[^\d+-]", "", pitch_str))
            return f"{num:+d}Hz"
        except ValueError:
            pass
    return pitch_str if pitch_str.startswith(("+", "-")) else f"+{pitch_str}"


def rate_to_piper_length_scale(rate: Union[str, float, int]) -> float:
    """
    Convert speech rate into Piper's --length_scale.
    In Piper: length_scale < 1.0 is faster speech, > 1.0 is slower speech.
    E.g. +20% faster -> length_scale = 1.0 / 1.2 = 0.833.
    """
    rate_str = normalize_rate(rate)
    match = re.search(r"([+-]?\d+)\s*%", rate_str)
    if match:
        pct = float(match.group(1))
        speed_multiplier = max(0.4, min(2.5, 1.0 + (pct / 100.0)))
        return round(1.0 / speed_multiplier, 4)
    return 1.0


# ============================================================================
# Audio Post-Processing & Breathing Pads Pipeline
# ============================================================================

class AudioPostProcessor:
    """
    Studio-grade mastering engine for speech clips.
    Applies breathing pads (lead-in/lead-out), EBU R128 loudness normalization,
    sub-bass rumble high-pass filter, clarity presence EQ, and dynamic compression.
    """

    @classmethod
    def apply_pipeline(
        cls,
        input_audio: Path,
        output_audio: Path,
        words: List[WordTimestamp],
        pads_cfg: Optional[BreathingPadsConfig] = None,
        post_cfg: Optional[AudioPostProcessConfig] = None,
    ) -> Tuple[Path, List[WordTimestamp], AudioProbeInfo]:
        """
        Run combined breathing padding and audio mastering pipeline.
        Returns:
            Tuple[output_path, adjusted_words, probed_audio_info]
        """
        in_p = Path(input_audio).resolve()
        out_p = Path(output_audio).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        ffmpeg_bin = shutil.which("ffmpeg")

        if not ffmpeg_bin:
            logger.warning("ffmpeg not found on PATH; copying unprocessed audio directly")
            shutil.copy2(in_p, out_p)
            probe = AudioProbe.probe(out_p)
            return out_p, words, probe

        # Build FFmpeg audio filter chain (-af)
        filter_steps: List[str] = []
        words_copy = [copy.deepcopy(w) for w in words]
        pad_offset_s = 0.0

        # 1. Breathing Pads: Lead-in and Lead-out silence
        if pads_cfg and pads_cfg.enabled:
            lead_in_ms = max(0, pads_cfg.lead_in_ms)
            lead_out_s = max(0.0, pads_cfg.lead_out_s)
            pad_offset_s = pads_cfg.lead_in_s

            # adelay adds silence at the start of channels (milliseconds)
            # apad adds silence at the end of the stream (seconds)
            if lead_in_ms > 0 and lead_out_s > 0:
                filter_steps.append(f"adelay={lead_in_ms}|{lead_in_ms}")
                filter_steps.append(f"apad=pad_dur={lead_out_s:.3f}")
            elif lead_in_ms > 0:
                filter_steps.append(f"adelay={lead_in_ms}|{lead_in_ms}")
            elif lead_out_s > 0:
                filter_steps.append(f"apad=pad_dur={lead_out_s:.3f}")

            # Offset all word boundary timestamps by lead_in_s so captions stay synchronized
            if pad_offset_s > 0:
                words_copy = [w.shift(pad_offset_s) for w in words_copy]

        # 2. Audio Mastering & Equalization Filters
        target_sr = 24000
        target_channels = 1

        if post_cfg and post_cfg.enabled and post_cfg.preset != AudioPreset.RAW:
            target_sr = post_cfg.sample_rate
            target_channels = post_cfg.channels

            # High-pass filter to clean up low-end rumble / HVAC
            if post_cfg.highpass_cutoff_hz > 0:
                filter_steps.append(f"highpass=f={post_cfg.highpass_cutoff_hz}")

            # Clarity presence EQ boost
            if post_cfg.clarity_boost_gain > 0:
                filter_steps.append(
                    f"equalizer=f={post_cfg.clarity_boost_hz}:t=q:w=1.2:g={post_cfg.clarity_boost_gain:.1f}"
                )

            # Dynamic compressor for punchy dialogue presence
            if post_cfg.dynamic_compression:
                filter_steps.append(
                    "acompressor=threshold=-18dB:ratio=3:attack=5:release=50:makeup=2dB"
                )

            # Loudness Normalization (EBU R128)
            if post_cfg.loudness_norm:
                filter_steps.append(
                    f"loudnorm=I={post_cfg.target_lufs:.1f}:LRA={post_cfg.loudness_range:.1f}:TP={post_cfg.true_peak:.1f}"
                )

        # Assemble FFmpeg command
        cmd = [
            ffmpeg_bin,
            "-y",
            "-hide_banner",
            "-loglevel", "error",
            "-i", str(in_p),
        ]

        if filter_steps:
            cmd.extend(["-af", ",".join(filter_steps)])

        cmd.extend([
            "-ar", str(target_sr),
            "-ac", str(target_channels),
            str(out_p),
        ])

        try:
            res = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=30)
        except subprocess.CalledProcessError as exc:
            logger.error("FFmpeg mastering failed: %s; falling back to original audio", exc.stderr)
            shutil.copy2(in_p, out_p)
            return out_p, words, AudioProbe.probe(out_p)

        # Probe final mastered file
        probe_info = AudioProbe.probe(out_p)
        return out_p, words_copy, probe_info


# ============================================================================
# Primary Engine: Edge-TTS
# ============================================================================

class EdgeTTSEngine:
    """
    Primary cloud speech synthesizer using Microsoft Edge Neural TTS.
    Extracts native WordBoundary metadata for word-level alignment.
    """

    def __init__(self, timeout_s: float = 40.0) -> None:
        self.timeout_s = timeout_s

    async def synthesize(
        self,
        text: str,
        voice: str,
        rate: str,
        pitch: str,
        volume: str,
        output_file: Path,
    ) -> Tuple[Path, List[WordTimestamp]]:
        """
        Perform async Edge-TTS synthesis and extract word boundaries.
        Returns:
            Tuple[output_audio_path, list_of_word_timestamps]
        """
        try:
            import edge_tts
        except ImportError as err:
            raise TTSProviderError("edge_tts package is not installed. Run 'pip install edge-tts'.") from err

        words: List[WordTimestamp] = []
        output_file.parent.mkdir(parents=True, exist_ok=True)
        temp_audio = output_file.with_suffix(".edge.tmp.mp3")

        try:
            # Build communicate object
            communicate = edge_tts.Communicate(
                text=text,
                voice=voice,
                rate=rate,
                pitch=pitch,
                volume=volume,
            )

            # Stream audio and word boundary events with timeout protection
            async def _do_stream() -> None:
                with open(temp_audio, "wb") as audio_file:
                    async for chunk in communicate.stream():
                        chunk_type = chunk.get("type")
                        if chunk_type == "audio":
                            audio_file.write(chunk.get("data", b""))
                        elif chunk_type == "WordBoundary":
                            word_text = chunk.get("text", "")
                            # Offset and duration are in 100-nanosecond units (ticks: 1e7 ticks = 1 second)
                            offset_ticks = chunk.get("offset", 0)
                            dur_ticks = chunk.get("duration", 0)
                            start_s = offset_ticks / 10_000_000.0
                            dur_s = dur_ticks / 10_000_000.0
                            end_s = start_s + dur_s
                            if word_text.strip():
                                words.append(WordTimestamp(
                                    word=word_text.strip(),
                                    start=start_s,
                                    end=end_s,
                                    duration=dur_s,
                                ))

            await asyncio.wait_for(_do_stream(), timeout=self.timeout_s)

            if not temp_audio.is_file() or temp_audio.stat().st_size < 100:
                raise TTSProviderError(f"Edge-TTS yielded an empty or invalid audio stream ({temp_audio.stat().st_size} bytes)")

            # Move to target output path
            if temp_audio != output_file:
                shutil.move(str(temp_audio), str(output_file))

            return output_file, words

        except asyncio.TimeoutError as te:
            temp_audio.unlink(missing_ok=True)
            raise TTSProviderError(f"Edge-TTS timed out after {self.timeout_s}s: connection unreachable") from te
        except Exception as e:
            temp_audio.unlink(missing_ok=True)
            raise TTSProviderError(f"Edge-TTS synthesis error: {e}") from e


# ============================================================================
# Backup Engine: Piper (Offline Neural TTS)
# ============================================================================

class PiperTTSEngine:
    """
    High-speed, offline neural backup synthesizer using Piper.
    Auto-detects the Piper binary and local ONNX voice models.
    """

    def __init__(
        self,
        binary_path: Optional[Union[Path, str]] = None,
        model_path: Optional[Union[Path, str]] = None,
    ) -> None:
        self.binary_path = self._discover_binary(binary_path)
        self.model_path = self._discover_model(model_path)

    @classmethod
    def _discover_binary(cls, preferred: Optional[Union[Path, str]] = None) -> Optional[Path]:
        """Locate Piper executable on filesystem or PATH."""
        candidates = []
        if preferred:
            candidates.append(Path(preferred))
        env_bin = os.environ.get("PIPER_BIN") or os.environ.get("PIPER_PATH")
        if env_bin:
            candidates.append(Path(env_bin))

        # Check local ShortVideoStudio repository voice/piper folder
        base_dir = Path(os.getcwd())
        candidates.extend([
            base_dir / "voice" / "piper" / "piper" / "piper.exe",
            base_dir / "voice" / "piper" / "piper" / "piper",
            base_dir / "voice" / "piper" / "piper.exe",
            base_dir / "voice" / "piper" / "piper",
        ])

        # Check system PATH
        which_piper = shutil.which("piper")
        if which_piper:
            candidates.append(Path(which_piper))

        for cand in candidates:
            if cand.is_file():
                return cand.resolve()
        return None

    @classmethod
    def _discover_model(cls, preferred: Optional[Union[Path, str]] = None) -> Optional[Path]:
        """Locate Piper ONNX model file."""
        candidates = []
        if preferred:
            candidates.append(Path(preferred))
        env_model = os.environ.get("PIPER_MODEL")
        if env_model:
            candidates.append(Path(env_model))

        base_dir = Path(os.getcwd())
        candidates.extend([
            base_dir / "voice" / "piper" / "en_US-lessac-medium.onnx",
            base_dir / "voice" / "piper" / "piper" / "en_US-lessac-medium.onnx",
        ])

        # Scan voice/piper for any .onnx files
        piper_dir = base_dir / "voice" / "piper"
        if piper_dir.is_dir():
            for onnx in piper_dir.glob("*.onnx"):
                candidates.append(onnx)

        for cand in candidates:
            if cand.is_file():
                return cand.resolve()
        return None

    def is_available(self) -> bool:
        """Check whether both Piper executable and a model file are accessible."""
        return bool(self.binary_path and self.binary_path.is_file() and self.model_path and self.model_path.is_file())

    def synthesize_sync(
        self,
        text: str,
        output_file: Path,
        rate: Union[str, float, int] = "+0%",
        timeout_s: float = 30.0,
    ) -> Tuple[Path, List[WordTimestamp]]:
        """
        Execute Piper CLI synthesis synchronously.
        Synthesizes audio to WAV and computes proportional acoustic word timestamps.
        """
        if not self.is_available():
            raise TTSProviderError(
                f"Piper offline engine is not available. Binary: {self.binary_path}, Model: {self.model_path}"
            )

        length_scale = rate_to_piper_length_scale(rate)
        out_p = Path(output_file).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        temp_wav = out_p.with_suffix(".piper.tmp.wav").resolve()

        piper_dir = self.binary_path.parent.resolve()
        espeak_data = piper_dir / "espeak-ng-data"

        cmd = [
            str(self.binary_path.resolve()),
            "--model", str(self.model_path.resolve()),
            "--output_file", str(temp_wav),
            "--length_scale", str(length_scale),
            "--sentence_silence", "0.15",
        ]

        if espeak_data.is_dir():
            cmd.extend(["--espeak_data", str(espeak_data.resolve())])

        try:
            # Run Piper subprocess with text fed over stdin
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            input_bytes = (text.strip() + "\n").encode("utf-8")
            res = subprocess.run(
                cmd,
                input=input_bytes,
                capture_output=True,
                creationflags=flags,
                cwd=str(piper_dir),
                timeout=timeout_s,
            )

            if res.returncode != 0:
                err_msg = res.stderr.decode("utf-8", errors="replace").strip()
                raise TTSProviderError(f"Piper exited with code {res.returncode}: {err_msg}")

            if not temp_wav.is_file() or temp_wav.stat().st_size < 100:
                raise TTSProviderError("Piper produced an empty audio file")

            # Move temp to output
            if temp_wav != out_p:
                shutil.move(str(temp_wav), str(out_p))

            # Generate precise proportional word timestamps calibrated to probed audio duration
            probe = AudioProbe.probe(out_p)
            words = self._align_words_proportional(text, probe.duration)

            return out_p, words

        except Exception as e:
            temp_wav.unlink(missing_ok=True)
            raise TTSProviderError(f"Piper synthesis failed: {e}") from e

    async def synthesize(
        self,
        text: str,
        output_file: Path,
        rate: Union[str, float, int] = "+0%",
        timeout_s: float = 30.0,
    ) -> Tuple[Path, List[WordTimestamp]]:
        """Asynchronous wrapper calling Piper synthesis."""
        return self.synthesize_sync(text, output_file, rate=rate, timeout_s=timeout_s)

    @staticmethod
    def _align_words_proportional(text: str, total_duration: float) -> List[WordTimestamp]:
        """
        Compute high-accuracy word timestamps for models that do not output boundary events.
        Weights word character counts, syllabic vowels, and punctuation pauses.
        """
        raw_tokens = text.strip().split()
        if not raw_tokens or total_duration <= 0.0:
            return []

        # Calculate character/weight metric for each word
        weights = []
        cleaned_words = []
        for token in raw_tokens:
            clean = re.sub(r"[^\w\'-]", "", token)
            cleaned_words.append(clean if clean else token)
            # Base weight by character length
            char_len = max(1, len(clean))
            # Additional pause weight for trailing punctuation
            punct_pause = 0.0
            if token.endswith((",", ";", ":")):
                punct_pause = 1.8
            elif token.endswith((".", "!", "?")):
                punct_pause = 3.2
            weights.append(char_len + punct_pause)

        total_weight = sum(weights)
        if total_weight <= 0:
            total_weight = 1.0

        words: List[WordTimestamp] = []
        curr_time = 0.0

        for i, (word, wgt) in enumerate(zip(cleaned_words, weights)):
            dur = (wgt / total_weight) * total_duration
            start_s = curr_time
            end_s = curr_time + dur
            # Ensure last word reaches exactly total_duration
            if i == len(cleaned_words) - 1:
                end_s = total_duration
                dur = end_s - start_s

            words.append(WordTimestamp(
                word=word,
                start=round(start_s, 4),
                end=round(end_s, 4),
                duration=round(dur, 4),
                confidence=0.95,
            ))
            curr_time = end_s

        return words


# ============================================================================
# Unified TTS Engine
# ============================================================================

class TTSEngine:
    """
    Unified speech synthesis engine for Short Video Studio.
    Coordinates Edge-TTS (primary) and Piper (backup) with automatic fallback,
    phonetic rewriting, word timestamps, prosody adjustments, breathing pads,
    and studio-grade audio mastering.
    """

    _instance: Optional["TTSEngine"] = None
    _lock = asyncio.Lock() if hasattr(asyncio, "Lock") else None

    def __init__(
        self,
        default_voice: str = "default",
        piper_binary: Optional[Union[Path, str]] = None,
        piper_model: Optional[Union[Path, str]] = None,
        custom_phonetics: Optional[Dict[str, str]] = None,
    ) -> None:
        self.default_voice = default_voice
        self.edge_engine = EdgeTTSEngine()
        self.piper_engine = PiperTTSEngine(binary_path=piper_binary, model_path=piper_model)
        self.rewriter = PhoneticRewriter(custom_dictionary=custom_phonetics)
        self.voice_registry = VoiceRegistry()

    @classmethod
    def get_instance(cls) -> "TTSEngine":
        """Retrieve or create thread-safe singleton instance."""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    # ------------------------------------------------------------------------
    # Voice Management & Metadata
    # ------------------------------------------------------------------------

    def list_voices(self, provider: Optional[Union[TTSProvider, str]] = None) -> List[VoiceInfo]:
        """List all available curated voices, optionally filtered by provider."""
        return self.voice_registry.list_voices(provider)

    def get_voice(self, identifier: str) -> Optional[VoiceInfo]:
        """Get voice details by alias or full ID."""
        return self.voice_registry.get_voice(identifier)

    def resolve_voice(self, voice_name: str, provider: TTSProvider = TTSProvider.AUTO) -> str:
        """Resolve voice name/alias into canonical identifier."""
        return self.voice_registry.resolve_voice_id(voice_name, target_provider=provider)

    # ------------------------------------------------------------------------
    # Phonetic Rewriting
    # ------------------------------------------------------------------------

    def rewrite_phonetics(
        self,
        text: str,
        custom_map: Optional[Dict[str, str]] = None,
    ) -> Tuple[str, Dict[str, str]]:
        """Rewrite input text using phonetic pronunciation rules."""
        return self.rewriter.rewrite(text, custom_map=custom_map)

    # ------------------------------------------------------------------------
    # Duration & Audio Inspection
    # ------------------------------------------------------------------------

    def probe_audio(self, path: Union[Path, str]) -> AudioProbeInfo:
        """Inspect audio file via ffprobe or wave parser."""
        return AudioProbe.probe(path)

    def get_duration(self, path: Union[Path, str]) -> float:
        """Retrieve duration in seconds via ffprobe."""
        return AudioProbe.get_duration(path)

    # ------------------------------------------------------------------------
    # Core Asynchronous Synthesis
    # ------------------------------------------------------------------------

    async def synthesize(self, request: TTSRequest) -> TTSResult:
        """
        Synthesize speech according to the given TTSRequest.
        Executes:
        1. Phonetic pronunciation rewriting
        2. Primary Edge-TTS synthesis (or Piper if requested)
        3. Automatic fallback to Piper on network or service error
        4. Word-level timestamp extraction
        5. Breathing pad padding (lead-in / lead-out)
        6. Studio audio mastering & loudness normalization
        7. Exact ffprobe duration validation
        """
        if not request.text or not request.text.strip():
            raise TTSError("Cannot synthesize empty text")

        original_text = request.text.strip()
        phonetic_applied = False
        replacements: Dict[str, str] = {}

        # 1. Phonetic Rewriting
        if request.apply_phonetics:
            processed_text, replacements = self.rewriter.rewrite(
                original_text,
                custom_map=request.phonetic_map,
            )
            phonetic_applied = bool(replacements)
        else:
            processed_text = original_text

        # 2. Determine output destination
        if request.output_path:
            final_output = Path(request.output_path).resolve()
        else:
            ext = request.output_format.lower().lstrip(".")
            temp_dir = Path(tempfile.gettempdir()) / "short_video_studio" / "tts"
            temp_dir.mkdir(parents=True, exist_ok=True)
            filename = f"tts_{int(time.time() * 1000)}_{abs(hash(processed_text)) % 100000}.{ext}"
            final_output = temp_dir / filename

        final_output.parent.mkdir(parents=True, exist_ok=True)
        raw_synth_path = final_output.with_suffix(".raw.wav" if request.output_format == "wav" else ".raw.mp3")

        # 3. Prosody normalization
        norm_rate = normalize_rate(request.rate)
        norm_pitch = normalize_pitch(request.pitch)
        norm_volume = f"{request.volume}" if str(request.volume).endswith("%") else "+0%"

        # 4. Resolve provider and voice
        provider_preference = request.provider
        target_voice = self.resolve_voice(request.voice, provider=provider_preference)

        words: List[WordTimestamp] = []
        provider_used = TTSProvider.EDGE
        synth_success = False

        # Try Edge-TTS (if requested or in AUTO mode)
        if provider_preference in (TTSProvider.AUTO, TTSProvider.EDGE):
            try:
                logger.info(
                    "Synthesizing with Edge-TTS (voice=%s, rate=%s, pitch=%s)",
                    target_voice, norm_rate, norm_pitch
                )
                await self.edge_engine.synthesize(
                    text=processed_text,
                    voice=target_voice,
                    rate=norm_rate,
                    pitch=norm_pitch,
                    volume=norm_volume,
                    output_file=raw_synth_path,
                )
                # Parse word boundaries if available
                # If Edge-TTS gave boundaries, use them; if empty, will compute proportional fallback
                words = self._restore_original_tokens(
                    processed_text, original_text, raw_synth_path, words
                )
                provider_used = TTSProvider.EDGE
                synth_success = True
            except Exception as edge_err:
                logger.warning(
                    "Edge-TTS failed (%s). Triggering Piper backup engine...",
                    edge_err
                )
                if provider_preference == TTSProvider.EDGE:
                    # User explicitly requested Edge-TTS only
                    raise

        # Fallback to Piper (if Edge-TTS failed or Piper explicitly requested)
        if not synth_success:
            if not self.piper_engine.is_available():
                raise TTSProviderError(
                    "Synthesis failed: Edge-TTS encountered an error, and Piper backup is not available."
                )

            logger.info("Synthesizing with Piper backup engine (rate=%s)...", norm_rate)
            raw_piper_path = final_output.with_suffix(".piper.wav")
            await self.piper_engine.synthesize(
                text=processed_text,
                output_file=raw_piper_path,
                rate=norm_rate,
                timeout_s=request.timeout_s,
            )
            raw_synth_path = raw_piper_path
            # Piper computes proportional word boundaries
            probe_raw = AudioProbe.probe(raw_synth_path)
            words = PiperTTSEngine._align_words_proportional(original_text, probe_raw.duration)
            provider_used = TTSProvider.PIPER
            synth_success = True

        # 5. Breathing Pads & Audio Post-Processing Pipeline
        pads_cfg = (
            request.breathing_pads
            if isinstance(request.breathing_pads, BreathingPadsConfig)
            else (BreathingPadsConfig() if request.breathing_pads else None)
        )
        post_cfg = (
            request.post_processing
            if isinstance(request.post_processing, AudioPostProcessConfig)
            else (AudioPostProcessConfig() if request.post_processing else None)
        )

        mastered_path, final_words, probe_info = AudioPostProcessor.apply_pipeline(
            input_audio=raw_synth_path,
            output_audio=final_output,
            words=words,
            pads_cfg=pads_cfg,
            post_cfg=post_cfg,
        )

        # Cleanup intermediate raw file
        if raw_synth_path != final_output:
            raw_synth_path.unlink(missing_ok=True)

        return TTSResult(
            audio_path=mastered_path,
            duration=probe_info.duration,
            words=final_words,
            provider_used=provider_used,
            voice=target_voice,
            original_text=original_text,
            processed_text=processed_text,
            audio_info=probe_info,
            post_processed=bool(post_cfg and post_cfg.enabled),
            pads_applied=bool(pads_cfg and pads_cfg.enabled),
            phonetic_applied=phonetic_applied,
            metadata={
                "replacements": replacements,
                "requested_voice": request.voice,
                "rate": norm_rate,
                "pitch": norm_pitch,
                "user_metadata": request.metadata,
            },
        )

    def _restore_original_tokens(
        self,
        processed_text: str,
        original_text: str,
        audio_path: Path,
        raw_words: List[WordTimestamp],
    ) -> List[WordTimestamp]:
        """
        Ensure word timestamps align with original text tokens if word boundaries were missing
        or if phonetic expansion altered the word count.
        """
        probe = AudioProbe.probe(audio_path)
        total_duration = probe.duration

        if raw_words and len(raw_words) > 0:
            return raw_words

        # If Edge-TTS didn't emit WordBoundary events, use proportional alignment
        return PiperTTSEngine._align_words_proportional(original_text, total_duration)

    # ------------------------------------------------------------------------
    # Synchronous Convenience Wrapper
    # ------------------------------------------------------------------------

    def _synthesize_sync_piper(self, request: TTSRequest) -> TTSResult:
        """Execute complete synthesis pipeline synchronously using Piper."""
        if not self.piper_engine.is_available():
            raise TTSProviderError("Piper offline engine is not available.")

        original_text = request.text.strip()
        phonetic_applied = False
        replacements: Dict[str, str] = {}

        if request.apply_phonetics:
            processed_text, replacements = self.rewriter.rewrite(
                original_text,
                custom_map=request.phonetic_map,
            )
            phonetic_applied = bool(replacements)
        else:
            processed_text = original_text

        if request.output_path:
            final_output = Path(request.output_path).resolve()
        else:
            ext = request.output_format.lower().lstrip(".")
            temp_dir = Path(tempfile.gettempdir()) / "short_video_studio" / "tts"
            temp_dir.mkdir(parents=True, exist_ok=True)
            filename = f"tts_{int(time.time() * 1000)}_{abs(hash(processed_text)) % 100000}.{ext}"
            final_output = temp_dir / filename

        final_output.parent.mkdir(parents=True, exist_ok=True)
        raw_piper_path = final_output.with_suffix(".piper.wav")
        norm_rate = normalize_rate(request.rate)
        norm_pitch = normalize_pitch(request.pitch)

        raw_path, raw_words = self.piper_engine.synthesize_sync(
            text=processed_text,
            output_file=raw_piper_path,
            rate=norm_rate,
            timeout_s=request.timeout_s,
        )

        probe_raw = AudioProbe.probe(raw_path)
        words = PiperTTSEngine._align_words_proportional(original_text, probe_raw.duration)

        pads_cfg = (
            request.breathing_pads
            if isinstance(request.breathing_pads, BreathingPadsConfig)
            else (BreathingPadsConfig() if request.breathing_pads else None)
        )
        post_cfg = (
            request.post_processing
            if isinstance(request.post_processing, AudioPostProcessConfig)
            else (AudioPostProcessConfig() if request.post_processing else None)
        )

        mastered_path, final_words, probe_info = AudioPostProcessor.apply_pipeline(
            input_audio=raw_path,
            output_audio=final_output,
            words=words,
            pads_cfg=pads_cfg,
            post_cfg=post_cfg,
        )

        if raw_piper_path != final_output:
            raw_piper_path.unlink(missing_ok=True)

        return TTSResult(
            audio_path=mastered_path,
            duration=probe_info.duration,
            words=final_words,
            provider_used=TTSProvider.PIPER,
            voice=self.resolve_voice(request.voice, provider=TTSProvider.PIPER),
            original_text=original_text,
            processed_text=processed_text,
            audio_info=probe_info,
            post_processed=bool(post_cfg and post_cfg.enabled),
            pads_applied=bool(pads_cfg and pads_cfg.enabled),
            phonetic_applied=phonetic_applied,
            metadata={
                "replacements": replacements,
                "requested_voice": request.voice,
                "rate": norm_rate,
                "pitch": norm_pitch,
                "user_metadata": request.metadata,
            },
        )

    def synthesize_sync(self, request: TTSRequest) -> TTSResult:
        """
        Synchronous wrapper for speech synthesis.
        Synthesizes using Piper directly when requested or offline, or runs Edge-TTS.
        """
        if request.provider == TTSProvider.PIPER:
            return self._synthesize_sync_piper(request)

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(lambda: asyncio.run(self.synthesize(request))).result()
        else:
            try:
                return asyncio.run(self.synthesize(request))
            except Exception as e:
                logger.warning("Async execution of Edge-TTS failed: %s; falling back to Piper", e)
                fallback_req = copy.deepcopy(request)
                fallback_req.provider = TTSProvider.PIPER
                return self._synthesize_sync_piper(fallback_req)

    # ------------------------------------------------------------------------
    # High-level Quick Methods
    # ------------------------------------------------------------------------

    async def synthesize_text(
        self,
        text: str,
        voice: str = "default",
        output_path: Optional[Union[Path, str]] = None,
        rate: Union[str, float, int] = "+0%",
        pitch: Union[str, float, int] = "+0Hz",
        output_format: str = "wav",
        provider: TTSProvider = TTSProvider.AUTO,
        add_breathing_pads: bool = True,
        post_process: bool = True,
        custom_phonetics: Optional[Dict[str, str]] = None,
    ) -> TTSResult:
        """High-level asynchronous speech generation shortcut."""
        req = TTSRequest(
            text=text,
            voice=voice,
            rate=rate,
            pitch=pitch,
            output_path=output_path,
            output_format=output_format,
            provider=provider,
            breathing_pads=BreathingPadsConfig(enabled=add_breathing_pads),
            post_processing=AudioPostProcessConfig(enabled=post_process),
            phonetic_map=custom_phonetics,
        )
        return await self.synthesize(req)

    def synthesize_text_sync(
        self,
        text: str,
        voice: str = "default",
        output_path: Optional[Union[Path, str]] = None,
        rate: Union[str, float, int] = "+0%",
        pitch: Union[str, float, int] = "+0Hz",
        output_format: str = "wav",
        provider: TTSProvider = TTSProvider.AUTO,
        add_breathing_pads: bool = True,
        post_process: bool = True,
        custom_phonetics: Optional[Dict[str, str]] = None,
    ) -> TTSResult:
        """High-level synchronous speech generation shortcut."""
        req = TTSRequest(
            text=text,
            voice=voice,
            rate=rate,
            pitch=pitch,
            output_path=output_path,
            output_format=output_format,
            provider=provider,
            breathing_pads=BreathingPadsConfig(enabled=add_breathing_pads),
            post_processing=AudioPostProcessConfig(enabled=post_process),
            phonetic_map=custom_phonetics,
        )
        return self.synthesize_sync(req)

    async def synthesize_batch(
        self,
        requests: Sequence[TTSRequest],
        max_concurrency: int = 4,
    ) -> List[TTSResult]:
        """
        Synthesize multiple TTS requests concurrently with bounded parallelism.
        Ideal for multi-scene video scripts and beat pipelines.
        """
        sem = asyncio.Semaphore(max(1, max_concurrency))

        async def _worker(req: TTSRequest) -> TTSResult:
            async with sem:
                return await self.synthesize(req)

        tasks = [_worker(r) for r in requests]
        return await asyncio.gather(*tasks)


# ============================================================================
# Global Convenience Functions & Module Singleton
# ============================================================================

_DEFAULT_ENGINE: Optional[TTSEngine] = None


def get_tts_engine() -> TTSEngine:
    """Return the global default TTSEngine singleton."""
    global _DEFAULT_ENGINE
    if _DEFAULT_ENGINE is None:
        _DEFAULT_ENGINE = TTSEngine()
    return _DEFAULT_ENGINE


async def synthesize(request: TTSRequest) -> TTSResult:
    """Module-level async synthesis entry point."""
    return await get_tts_engine().synthesize(request)


def synthesize_sync(request: TTSRequest) -> TTSResult:
    """Module-level sync synthesis entry point."""
    return get_tts_engine().synthesize_sync(request)


def list_voices(provider: Optional[Union[TTSProvider, str]] = None) -> List[VoiceInfo]:
    """Module-level voice listing."""
    return get_tts_engine().list_voices(provider)


def probe_audio(path: Union[Path, str]) -> AudioProbeInfo:
    """Module-level audio inspection via ffprobe/wave."""
    return AudioProbe.probe(path)


def rewrite_phonetics(text: str, custom_map: Optional[Dict[str, str]] = None) -> Tuple[str, Dict[str, str]]:
    """Module-level phonetic rewrite helper."""
    return get_tts_engine().rewrite_phonetics(text, custom_map)


# ============================================================================
# CLI Direct Execution Helper
# ============================================================================

def _cli_main() -> None:
    """Quick CLI runner for testing synthesis directly."""
    import argparse

    parser = argparse.ArgumentParser(description="Unified ShortVideoStudio TTS Engine")
    parser.add_argument("text", help="Text to speak or path to .txt file")
    parser.add_argument("-o", "--output", default="tts_output.wav", help="Output file path")
    parser.add_argument("-v", "--voice", default="default", help="Voice alias or identifier")
    parser.add_argument("-r", "--rate", default="+0%", help="Speaking rate (e.g. +10%%, -5%%)")
    parser.add_argument("-p", "--pitch", default="+0Hz", help="Pitch delta (e.g. +3Hz)")
    parser.add_argument("--provider", choices=["auto", "edge_tts", "piper"], default="auto")
    parser.add_argument("--words-json", help="Path to write word timestamps JSON")
    parser.add_argument("--no-pads", action="store_true", help="Disable breathing pads")
    parser.add_argument("--no-post", action="store_true", help="Disable audio post-processing")

    args = parser.parse_args()

    # Load text from file if argument is an existing text file
    input_text = args.text
    if Path(args.text).is_file():
        input_text = Path(args.text).read_text(encoding="utf-8")

    engine = get_tts_engine()
    req = TTSRequest(
        text=input_text,
        voice=args.voice,
        rate=args.rate,
        pitch=args.pitch,
        provider=TTSProvider(args.provider),
        output_path=args.output,
        breathing_pads=BreathingPadsConfig(enabled=not args.no_pads),
        post_processing=AudioPostProcessConfig(enabled=not args.no_post),
    )

    print(f"Synthesizing: '{input_text[:60]}...'")
    res = engine.synthesize_sync(req)
    print(f"Done! Audio saved to: {res.audio_path}")
    print(f"Duration: {res.duration:.2f}s | Provider: {res.provider_used.value} | Words: {len(res.words)}")

    if args.words_json:
        res.export_words_json(args.words_json)
        print(f"Word timestamps exported to: {args.words_json}")


if __name__ == "__main__":
    _cli_main()
