"""
Edge-TTS client wrapper providing asynchronous and synchronous speech synthesis.

Key features:
- Asynchronous and synchronous Text-to-Speech synthesis
- Rich voice catalog query, filtering (by locale, gender, language), and offline fallbacks
- Full SSML generation, parsing, validation, and custom prosody tags
- Precise word boundary and subtitle cue extraction (offsets and durations)
- Fine-grained rate, pitch, and volume controls (supporting float/int and string formats)
- Output to MP3 and WAV (via high-fidelity PCM conversion)
- Real-time audio chunk streaming with boundary metadata
- Subtitle export to SRT, WebVTT, and JSON
"""

from __future__ import annotations

import asyncio
import datetime
import html
import io
import json
import logging
import os
import re
import shutil
import subprocess
import threading
import tempfile
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import (
    Any,
    AsyncIterator,
    Dict,
    Iterable,
    List,
    Optional,
    Sequence,
    Tuple,
    Union,
)

logger = logging.getLogger("ai_platform.speech.edge_tts")

# Curated neural voices fallback catalog across major languages
FALLBACK_VOICES: List[Dict[str, Any]] = [
    {
        "Name": "Microsoft Server Speech Text to Speech Voice (en-US, JennyNeural)",
        "ShortName": "en-US-JennyNeural",
        "Gender": "Female",
        "Locale": "en-US",
        "Language": "en",
        "SuggestedCodec": "audio-24khz-48kbitrate-mono-mp3",
        "FriendlyName": "Microsoft Jenny Online (Natural) - English (United States)",
        "Status": "GA",
        "VoiceTag": {"ContentCategories": ["General"], "VoicePersonalities": ["Friendly", "Warm"]},
    },
    {
        "Name": "Microsoft Server Speech Text to Speech Voice (en-US, GuyNeural)",
        "ShortName": "en-US-GuyNeural",
        "Gender": "Male",
        "Locale": "en-US",
        "Language": "en",
        "SuggestedCodec": "audio-24khz-48kbitrate-mono-mp3",
        "FriendlyName": "Microsoft Guy Online (Natural) - English (United States)",
        "Status": "GA",
        "VoiceTag": {"ContentCategories": ["News", "General"], "VoicePersonalities": ["Passionate"]},
    },
    {
        "Name": "Microsoft Server Speech Text to Speech Voice (en-US, AriaNeural)",
        "ShortName": "en-US-AriaNeural",
        "Gender": "Female",
        "Locale": "en-US",
        "Language": "en",
        "SuggestedCodec": "audio-24khz-48kbitrate-mono-mp3",
        "FriendlyName": "Microsoft Aria Online (Natural) - English (United States)",
        "Status": "GA",
        "VoiceTag": {"ContentCategories": ["News"], "VoicePersonalities": ["Positive", "Confident"]},
    },
    {
        "Name": "Microsoft Server Speech Text to Speech Voice (en-US, ChristopherNeural)",
        "ShortName": "en-US-ChristopherNeural",
        "Gender": "Male",
        "Locale": "en-US",
        "Language": "en",
        "SuggestedCodec": "audio-24khz-48kbitrate-mono-mp3",
        "FriendlyName": "Microsoft Christopher Online (Natural) - English (United States)",
        "Status": "GA",
        "VoiceTag": {"ContentCategories": ["General"], "VoicePersonalities": ["Reliable"]},
    },
    {
        "Name": "Microsoft Server Speech Text to Speech Voice (en-GB, SoniaNeural)",
        "ShortName": "en-GB-SoniaNeural",
        "Gender": "Female",
        "Locale": "en-GB",
        "Language": "en",
        "SuggestedCodec": "audio-24khz-48kbitrate-mono-mp3",
        "FriendlyName": "Microsoft Sonia Online (Natural) - English (United Kingdom)",
        "Status": "GA",
        "VoiceTag": {"ContentCategories": ["General"], "VoicePersonalities": ["Friendly"]},
    },
    {
        "Name": "Microsoft Server Speech Text to Speech Voice (en-GB, RyanNeural)",
        "ShortName": "en-GB-RyanNeural",
        "Gender": "Male",
        "Locale": "en-GB",
        "Language": "en",
        "SuggestedCodec": "audio-24khz-48kbitrate-mono-mp3",
        "FriendlyName": "Microsoft Ryan Online (Natural) - English (United Kingdom)",
        "Status": "GA",
        "VoiceTag": {"ContentCategories": ["General"], "VoicePersonalities": ["Positive"]},
    },
    {
        "Name": "Microsoft Server Speech Text to Speech Voice (en-AU, NatashaNeural)",
        "ShortName": "en-AU-NatashaNeural",
        "Gender": "Female",
        "Locale": "en-AU",
        "Language": "en",
        "SuggestedCodec": "audio-24khz-48kbitrate-mono-mp3",
        "FriendlyName": "Microsoft Natasha Online (Natural) - English (Australia)",
        "Status": "GA",
        "VoiceTag": {"ContentCategories": ["General"], "VoicePersonalities": ["Friendly"]},
    },
    {
        "Name": "Microsoft Server Speech Text to Speech Voice (en-IN, NeerjaNeural)",
        "ShortName": "en-IN-NeerjaNeural",
        "Gender": "Female",
        "Locale": "en-IN",
        "Language": "en",
        "SuggestedCodec": "audio-24khz-48kbitrate-mono-mp3",
        "FriendlyName": "Microsoft Neerja Online (Natural) - English (India)",
        "Status": "GA",
        "VoiceTag": {"ContentCategories": ["General"], "VoicePersonalities": ["Friendly"]},
    },
    {
        "Name": "Microsoft Server Speech Text to Speech Voice (en-IN, PrabhatNeural)",
        "ShortName": "en-IN-PrabhatNeural",
        "Gender": "Male",
        "Locale": "en-IN",
        "Language": "en",
        "SuggestedCodec": "audio-24khz-48kbitrate-mono-mp3",
        "FriendlyName": "Microsoft Prabhat Online (Natural) - English (India)",
        "Status": "GA",
        "VoiceTag": {"ContentCategories": ["General"], "VoicePersonalities": ["Reliable"]},
    },
    {
        "Name": "Microsoft Server Speech Text to Speech Voice (es-ES, ElviraNeural)",
        "ShortName": "es-ES-ElviraNeural",
        "Gender": "Female",
        "Locale": "es-ES",
        "Language": "es",
        "SuggestedCodec": "audio-24khz-48kbitrate-mono-mp3",
        "FriendlyName": "Microsoft Elvira Online (Natural) - Spanish (Spain)",
        "Status": "GA",
        "VoiceTag": {"ContentCategories": ["General"], "VoicePersonalities": ["Warm"]},
    },
    {
        "Name": "Microsoft Server Speech Text to Speech Voice (fr-FR, DeniseNeural)",
        "ShortName": "fr-FR-DeniseNeural",
        "Gender": "Female",
        "Locale": "fr-FR",
        "Language": "fr",
        "SuggestedCodec": "audio-24khz-48kbitrate-mono-mp3",
        "FriendlyName": "Microsoft Denise Online (Natural) - French (France)",
        "Status": "GA",
        "VoiceTag": {"ContentCategories": ["General"], "VoicePersonalities": ["Friendly"]},
    },
    {
        "Name": "Microsoft Server Speech Text to Speech Voice (de-DE, KatjaNeural)",
        "ShortName": "de-DE-KatjaNeural",
        "Gender": "Female",
        "Locale": "de-DE",
        "Language": "de",
        "SuggestedCodec": "audio-24khz-48kbitrate-mono-mp3",
        "FriendlyName": "Microsoft Katja Online (Natural) - German (Germany)",
        "Status": "GA",
        "VoiceTag": {"ContentCategories": ["General"], "VoicePersonalities": ["Positive"]},
    },
    {
        "Name": "Microsoft Server Speech Text to Speech Voice (ja-JP, NanamiNeural)",
        "ShortName": "ja-JP-NanamiNeural",
        "Gender": "Female",
        "Locale": "ja-JP",
        "Language": "ja",
        "SuggestedCodec": "audio-24khz-48kbitrate-mono-mp3",
        "FriendlyName": "Microsoft Nanami Online (Natural) - Japanese (Japan)",
        "Status": "GA",
        "VoiceTag": {"ContentCategories": ["General"], "VoicePersonalities": ["Friendly"]},
    },
    {
        "Name": "Microsoft Server Speech Text to Speech Voice (zh-CN, XiaoxiaoNeural)",
        "ShortName": "zh-CN-XiaoxiaoNeural",
        "Gender": "Female",
        "Locale": "zh-CN",
        "Language": "zh",
        "SuggestedCodec": "audio-24khz-48kbitrate-mono-mp3",
        "FriendlyName": "Microsoft Xiaoxiao Online (Natural) - Chinese (Mainland)",
        "Status": "GA",
        "VoiceTag": {"ContentCategories": ["News"], "VoicePersonalities": ["Warm"]},
    },
    {
        "Name": "Microsoft Server Speech Text to Speech Voice (hi-IN, SwaraNeural)",
        "ShortName": "hi-IN-SwaraNeural",
        "Gender": "Female",
        "Locale": "hi-IN",
        "Language": "hi",
        "SuggestedCodec": "audio-24khz-48kbitrate-mono-mp3",
        "FriendlyName": "Microsoft Swara Online (Natural) - Hindi (India)",
        "Status": "GA",
        "VoiceTag": {"ContentCategories": ["General"], "VoicePersonalities": ["Friendly"]},
    },
    {
        "Name": "Microsoft Server Speech Text to Speech Voice (hi-IN, MadhurNeural)",
        "ShortName": "hi-IN-MadhurNeural",
        "Gender": "Male",
        "Locale": "hi-IN",
        "Language": "hi",
        "SuggestedCodec": "audio-24khz-48kbitrate-mono-mp3",
        "FriendlyName": "Microsoft Madhur Online (Natural) - Hindi (India)",
        "Status": "GA",
        "VoiceTag": {"ContentCategories": ["General"], "VoicePersonalities": ["Warm"]},
    },
]


class AudioFormat(str, Enum):
    """Supported output audio formats."""
    MP3 = "mp3"
    WAV = "wav"


@dataclass
class TTSVoice:
    """Metadata for a text-to-speech neural voice."""
    name: str
    short_name: str
    gender: str
    locale: str
    language: str
    friendly_name: str
    suggested_codec: str = "audio-24khz-48kbitrate-mono-mp3"
    status: str = "GA"
    content_categories: List[str] = field(default_factory=list)
    voice_personalities: List[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> TTSVoice:
        locale = data.get("Locale", "")
        lang = locale.split("-")[0] if "-" in locale else locale
        voice_tag = data.get("VoiceTag", {}) or {}
        return cls(
            name=data.get("Name", ""),
            short_name=data.get("ShortName", ""),
            gender=data.get("Gender", "Unknown"),
            locale=locale,
            language=data.get("Language", lang),
            friendly_name=data.get("FriendlyName", data.get("ShortName", "")),
            suggested_codec=data.get("SuggestedCodec", "audio-24khz-48kbitrate-mono-mp3"),
            status=data.get("Status", "GA"),
            content_categories=voice_tag.get("ContentCategories", []),
            voice_personalities=voice_tag.get("VoicePersonalities", []),
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class WordBoundary:
    """Word boundary timestamp data extracted during synthesis."""
    word: str
    start: float  # seconds
    end: float  # seconds
    duration: float  # seconds
    offset_units: int = 0  # 100ns units
    duration_units: int = 0  # 100ns units
    boundary_type: str = "WordBoundary"

    @classmethod
    def from_edge_chunk(cls, chunk: Dict[str, Any]) -> WordBoundary:
        """Parse raw Edge-TTS boundary event chunk."""
        offset_units = int(chunk.get("offset", 0))
        duration_units = int(chunk.get("duration", 0))
        # Edge TTS offsets and durations are in 100-nanosecond ticks (1e-7 s)
        start_sec = round(offset_units / 10_000_000.0, 4)
        dur_sec = round(duration_units / 10_000_000.0, 4)
        end_sec = round(start_sec + dur_sec, 4)
        text = str(chunk.get("text", "")).strip()

        return cls(
            word=text,
            start=start_sec,
            end=end_sec,
            duration=dur_sec,
            offset_units=offset_units,
            duration_units=duration_units,
            boundary_type=chunk.get("type", "WordBoundary"),
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class TTSResult:
    """Complete result of a speech synthesis operation."""
    audio_bytes: bytes
    audio_path: Optional[str] = None
    format: str = "mp3"
    duration: float = 0.0  # seconds
    voice: str = "en-US-JennyNeural"
    rate: str = "+0%"
    pitch: str = "+0Hz"
    volume: str = "+0%"
    word_boundaries: List[WordBoundary] = field(default_factory=list)
    sample_rate: int = 24000
    channels: int = 1
    text: str = ""
    is_ssml: bool = False

    def save(self, output_path: Union[str, Path]) -> str:
        """Save the audio stream to a file path."""
        p = Path(output_path).resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "wb") as f:
            f.write(self.audio_bytes)
        self.audio_path = str(p)
        return self.audio_path

    def to_json(self, indent: int = 2) -> str:
        """Export result metadata and word boundaries to JSON string."""
        data = {
            "format": self.format,
            "duration": self.duration,
            "voice": self.voice,
            "rate": self.rate,
            "pitch": self.pitch,
            "volume": self.volume,
            "sample_rate": self.sample_rate,
            "channels": self.channels,
            "word_count": len(self.word_boundaries),
            "text": self.text,
            "is_ssml": self.is_ssml,
            "word_boundaries": [wb.to_dict() for wb in self.word_boundaries],
        }
        return json.dumps(data, indent=indent, ensure_ascii=False)

    def to_srt(
        self,
        max_words_per_line: int = 7,
        max_duration_sec: float = 3.5,
    ) -> str:
        """
        Generate SubRip (.srt) subtitle content from word boundaries.
        Groups words into subtitle cues according to word limits and pause durations.
        """
        if not self.word_boundaries:
            if self.text and self.duration > 0:
                # Single cue fallback
                start_str = _format_srt_timestamp(0.0)
                end_str = _format_srt_timestamp(self.duration)
                return f"1\n{start_str} --> {end_str}\n{self.text}\n"
            return ""

        cues: List[Tuple[float, float, str]] = []
        current_words: List[str] = []
        cue_start = 0.0
        cue_end = 0.0

        for i, wb in enumerate(self.word_boundaries):
            if not current_words:
                cue_start = wb.start
                cue_end = wb.end
                current_words.append(wb.word)
                continue

            gap = wb.start - cue_end
            exceeds_words = len(current_words) >= max_words_per_line
            exceeds_time = (wb.end - cue_start) >= max_duration_sec
            pause_break = gap > 0.45

            if exceeds_words or exceeds_time or pause_break:
                cues.append((cue_start, cue_end, " ".join(current_words)))
                current_words = [wb.word]
                cue_start = wb.start
                cue_end = wb.end
            else:
                current_words.append(wb.word)
                cue_end = wb.end

        if current_words:
            cues.append((cue_start, cue_end, " ".join(current_words)))

        lines = []
        for idx, (st, et, cue_text) in enumerate(cues, 1):
            lines.append(f"{idx}")
            lines.append(f"{_format_srt_timestamp(st)} --> {_format_srt_timestamp(et)}")
            lines.append(f"{cue_text}\n")

        return "\n".join(lines).strip() + "\n"

    def to_vtt(
        self,
        max_words_per_line: int = 7,
        max_duration_sec: float = 3.5,
    ) -> str:
        """Generate WebVTT (.vtt) subtitle content from word boundaries."""
        srt = self.to_srt(max_words_per_line=max_words_per_line, max_duration_sec=max_duration_sec)
        # Convert SRT timestamps (00:00:00,000) to WebVTT (00:00:00.000)
        vtt_body = re.sub(r"(\d{2}:\d{2}:\d{2}),(\d{3})", r"\1.\2", srt)
        return f"WEBVTT\n\n{vtt_body}"


def _format_srt_timestamp(seconds: float) -> str:
    """Format floating point seconds to SRT timestamp: HH:MM:SS,mmm"""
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


class SSMLBuilder:
    """
    Fluent builder for Microsoft Cognitive Services Speech Synthesis Markup Language (SSML).
    Allows setting voices, prosody (pitch, rate, volume), pauses, emphasis, and phonemes.
    """

    def __init__(
        self,
        voice: str = "en-US-JennyNeural",
        lang: str = "en-US",
        rate: str = "+0%",
        pitch: str = "+0Hz",
        volume: str = "+0%",
    ) -> None:
        self.voice = voice
        self.lang = lang
        self.rate = rate
        self.pitch = pitch
        self.volume = volume
        self.elements: List[str] = []

    def text(self, content: str) -> SSMLBuilder:
        """Append escaped text content."""
        self.elements.append(html.escape(content))
        return self

    def raw_xml(self, xml_content: str) -> SSMLBuilder:
        """Append unescaped XML fragment."""
        self.elements.append(xml_content)
        return self

    def pause(self, time_s: Union[float, int, str]) -> SSMLBuilder:
        """Insert a pause/break (e.g. 0.5s or '500ms')."""
        if isinstance(time_s, (int, float)):
            val = f"{int(time_s * 1000)}ms"
        else:
            val = str(time_s)
        self.elements.append(f'<break time="{val}" />')
        return self

    def emphasis(self, content: str, level: str = "moderate") -> SSMLBuilder:
        """Add emphasized speech ('strong', 'moderate', 'reduced')."""
        esc = html.escape(content)
        self.elements.append(f'<emphasis level="{level}">{esc}</emphasis>')
        return self

    def prosody(
        self,
        content: str,
        rate: Optional[str] = None,
        pitch: Optional[str] = None,
        volume: Optional[str] = None,
    ) -> SSMLBuilder:
        """Add sub-prosody tag wrapping specific text."""
        attrs = []
        if rate is not None:
            attrs.append(f'rate="{rate}"')
        if pitch is not None:
            attrs.append(f'pitch="{pitch}"')
        if volume is not None:
            attrs.append(f'volume="{volume}"')
        attr_str = " ".join(attrs)
        esc = html.escape(content)
        self.elements.append(f"<prosody {attr_str}>{esc}</prosody>")
        return self

    def say_as(self, content: str, interpret_as: str, format_str: Optional[str] = None) -> SSMLBuilder:
        """Interpret text as digits, date, time, telephone, etc."""
        esc = html.escape(content)
        fmt = f' format="{format_str}"' if format_str else ""
        self.elements.append(f'<say-as interpret-as="{interpret_as}"{fmt}>{esc}</say-as>')
        return self

    def build(self) -> str:
        """Build the final XML string."""
        inner = "".join(self.elements)
        return (
            "<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' "
            f"xml:lang='{self.lang}'>"
            f"<voice name='{self.voice}'>"
            f"<prosody pitch='{self.pitch}' rate='{self.rate}' volume='{self.volume}'>"
            f"{inner}"
            "</prosody>"
            "</voice>"
            "</speak>"
        )

    def __str__(self) -> str:
        return self.build()


def is_ssml(text: str) -> bool:
    """Check if input text is already an SSML document."""
    s = text.strip()
    return s.startswith("<speak") and s.endswith("</speak>")


def strip_ssml(text: str) -> str:
    """Strip XML/SSML tags to retrieve plain text."""
    clean = re.sub(r"<[^>]+>", "", text)
    return html.unescape(clean).strip()


def normalize_rate(rate: Union[str, float, int]) -> str:
    """
    Format rate value into Edge-TTS string (e.g. '+20%', '-15%').
    Accepts floats (1.2 -> '+20%', 0.8 -> '-20%', 1.0 -> '+0%') or strings.
    """
    if isinstance(rate, (int, float)):
        diff = int(round((rate - 1.0) * 100))
        return f"+{diff}%" if diff >= 0 else f"{diff}%"
    s = str(rate).strip()
    if not s:
        return "+0%"
    if re.match(r"^[+-]?\d+%$", s):
        return s if s.startswith(("+", "-")) else f"+{s}"
    return "+0%"


def normalize_pitch(pitch: Union[str, float, int]) -> str:
    """
    Format pitch value into Edge-TTS string (e.g. '+5Hz', '-10Hz', '+2st').
    Accepts integers/floats (10 -> '+10Hz', -5 -> '-5Hz') or strings.
    """
    if isinstance(pitch, (int, float)):
        val = int(round(pitch))
        return f"+{val}Hz" if val >= 0 else f"{val}Hz"
    s = str(pitch).strip()
    if not s:
        return "+0Hz"
    if re.match(r"^[+-]?\d+(Hz|hz|st|ST|%)$", s):
        return s if s.startswith(("+", "-")) else f"+{s}"
    return "+0Hz"


def normalize_volume(volume: Union[str, float, int]) -> str:
    """
    Format volume value into Edge-TTS string (e.g. '+10%', '-20%').
    Accepts floats (1.1 -> '+10%', 0.8 -> '-20%') or strings.
    """
    if isinstance(volume, (int, float)):
        diff = int(round((volume - 1.0) * 100))
        return f"+{diff}%" if diff >= 0 else f"{diff}%"
    s = str(volume).strip()
    if not s:
        return "+0%"
    if re.match(r"^[+-]?\d+%$", s):
        return s if s.startswith(("+", "-")) else f"+{s}"
    return "+0%"


def is_online(timeout: float = 0.3) -> bool:
    """Fast check whether outbound internet socket connectivity is available without DNS delay."""
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(timeout)
        s.connect(("1.1.1.1", 53))
        s.close()
        return True
    except Exception:
        return False


class EdgeTTSClient:
    """
    High-performance Edge-TTS client wrapper with async/sync capabilities,
    word boundary timestamp extraction, SSML generation, and audio format conversion.
    """

    def __init__(
        self,
        default_voice: str = "en-US-JennyNeural",
        default_rate: Union[str, float] = "+0%",
        default_pitch: Union[str, float, int] = "+0Hz",
        default_volume: Union[str, float] = "+0%",
        proxy: Optional[str] = None,
        connect_timeout: int = 15,
        receive_timeout: int = 60,
    ) -> None:
        self.default_voice = default_voice
        self.default_rate = normalize_rate(default_rate)
        self.default_pitch = normalize_pitch(default_pitch)
        self.default_volume = normalize_volume(default_volume)
        self.proxy = proxy
        self.connect_timeout = connect_timeout
        self.receive_timeout = receive_timeout
        self._cached_voices: Optional[List[TTSVoice]] = None
        self._lock = threading.Lock()

    async def list_voices(
        self,
        locale: Optional[str] = None,
        gender: Optional[str] = None,
        language: Optional[str] = None,
        search: Optional[str] = None,
        force_refresh: bool = False,
    ) -> List[TTSVoice]:
        """
        List available Edge TTS voices with optional filtering.
        Caches voice list in memory; falls back to curated catalog if offline.
        """
        with self._lock:
            if self._cached_voices is None or force_refresh:
                if not is_online():
                    self._cached_voices = [TTSVoice.from_dict(v) for v in FALLBACK_VOICES]
                else:
                    try:
                        import edge_tts

                        voices_data = await asyncio.wait_for(
                            edge_tts.list_voices(proxy=self.proxy),
                            timeout=min(float(self.connect_timeout), 5.0),
                        )
                        self._cached_voices = [TTSVoice.from_dict(v) for v in voices_data]
                        logger.debug(f"Loaded {len(self._cached_voices)} voices from Edge TTS service.")
                    except Exception as e:
                        logger.debug(
                            f"Could not fetch online voices from Edge TTS ({e}). Using offline fallback catalog."
                        )
                        self._cached_voices = [TTSVoice.from_dict(v) for v in FALLBACK_VOICES]

        voices = self._cached_voices or []

        # Apply filters
        if locale:
            norm_loc = locale.strip().lower()
            voices = [v for v in voices if v.locale.lower() == norm_loc]

        if language:
            norm_lang = language.strip().lower()
            voices = [v for v in voices if v.language.lower() == norm_lang]

        if gender:
            norm_gen = gender.strip().lower()
            voices = [v for v in voices if v.gender.lower() == norm_gen]

        if search:
            query = search.strip().lower()
            voices = [
                v
                for v in voices
                if query in v.short_name.lower()
                or query in v.friendly_name.lower()
                or query in v.locale.lower()
            ]

        return voices

    def list_voices_sync(
        self,
        locale: Optional[str] = None,
        gender: Optional[str] = None,
        language: Optional[str] = None,
        search: Optional[str] = None,
    ) -> List[TTSVoice]:
        """Synchronous wrapper for list_voices."""
        if self._cached_voices is not None:
            voices = self._cached_voices
        elif not is_online():
            self._cached_voices = [TTSVoice.from_dict(v) for v in FALLBACK_VOICES]
            voices = self._cached_voices
        else:
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                loop = None

            if loop and loop.is_running():
                import concurrent.futures

                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                    return pool.submit(
                        asyncio.run,
                        self.list_voices(locale=locale, gender=gender, language=language, search=search),
                    ).result()
            else:
                return asyncio.run(
                    self.list_voices(locale=locale, gender=gender, language=language, search=search)
                )

        # Apply filters to cached/fallback voices
        if locale:
            norm_loc = locale.strip().lower()
            voices = [v for v in voices if v.locale.lower() == norm_loc]

        if language:
            norm_lang = language.strip().lower()
            voices = [v for v in voices if v.language.lower() == norm_lang]

        if gender:
            norm_gen = gender.strip().lower()
            voices = [v for v in voices if v.gender.lower() == norm_gen]

        if search:
            query = search.strip().lower()
            voices = [
                v
                for v in voices
                if query in v.short_name.lower()
                or query in v.friendly_name.lower()
                or query in v.locale.lower()
            ]

        return voices

    async def get_voice(self, voice_name: str) -> Optional[TTSVoice]:
        """Retrieve voice metadata by short name (e.g. 'en-US-GuyNeural')."""
        voices = await self.list_voices()
        norm = voice_name.strip().lower()
        for v in voices:
            if v.short_name.lower() == norm or v.name.lower() == norm:
                return v
        return None

    def build_ssml(
        self,
        text: str,
        voice: Optional[str] = None,
        rate: Optional[Union[str, float]] = None,
        pitch: Optional[Union[str, float, int]] = None,
        volume: Optional[Union[str, float]] = None,
        lang: str = "en-US",
        pauses: Optional[Sequence[Tuple[str, float]]] = None,
    ) -> str:
        """
        Build a formatted SSML string.
        Optionally accepts pause tuples: (after_phrase, pause_seconds).
        """
        target_voice = voice or self.default_voice
        target_rate = normalize_rate(rate) if rate is not None else self.default_rate
        target_pitch = normalize_pitch(pitch) if pitch is not None else self.default_pitch
        target_volume = normalize_volume(volume) if volume is not None else self.default_volume

        builder = SSMLBuilder(
            voice=target_voice,
            lang=lang,
            rate=target_rate,
            pitch=target_pitch,
            volume=target_volume,
        )

        if not pauses:
            builder.text(text)
        else:
            # Insert custom pauses at matching phrases
            remaining = text
            for phrase, pause_s in pauses:
                if phrase in remaining:
                    part, _, remaining = remaining.partition(phrase)
                    builder.text(part + phrase)
                    builder.pause(pause_s)
            if remaining:
                builder.text(remaining)

        return builder.build()

    async def synthesize(
        self,
        text: str,
        voice: Optional[str] = None,
        rate: Optional[Union[str, float]] = None,
        pitch: Optional[Union[str, float, int]] = None,
        volume: Optional[Union[str, float]] = None,
        format: Union[str, AudioFormat] = AudioFormat.MP3,
        output_path: Optional[Union[str, Path]] = None,
        boundary: str = "WordBoundary",
        sample_rate: int = 24000,
    ) -> TTSResult:
        """
        Asynchronously synthesize text or SSML into audio.

        Args:
            text: Plain text or valid SSML string (<speak>...</speak>).
            voice: Voice name (e.g. 'en-US-JennyNeural'). Defaults to client setting.
            rate: Speed modifier ('+20%', 1.2, '-10%', 0.8).
            pitch: Pitch modifier ('+5Hz', 10, '-10Hz').
            volume: Volume modifier ('+10%', 1.1, '-20%').
            format: Output format ('mp3' or 'wav').
            output_path: Optional file path to automatically save audio.
            boundary: 'WordBoundary' or 'SentenceBoundary' for alignment cues.
            sample_rate: Output sample rate for WAV conversion (default 24000).

        Returns:
            TTSResult containing audio bytes, duration, word boundaries, and format.
        """
        import edge_tts

        selected_voice = voice or self.default_voice
        selected_rate = normalize_rate(rate) if rate is not None else self.default_rate
        selected_pitch = normalize_pitch(pitch) if pitch is not None else self.default_pitch
        selected_volume = normalize_volume(volume) if volume is not None else self.default_volume

        target_format = AudioFormat(str(format).lower())
        input_is_ssml = is_ssml(text)

        # Initialize Communicate instance
        if input_is_ssml:
            # Edge-TTS accepts plain text and wraps it in its internal SSML.
            # If input is SSML, extract the inner text or pass cleaned content to Communicate.
            raw_text = strip_ssml(text)
            communicate = edge_tts.Communicate(
                text=raw_text,
                voice=selected_voice,
                rate=selected_rate,
                pitch=selected_pitch,
                volume=selected_volume,
                boundary="WordBoundary" if boundary == "WordBoundary" else "SentenceBoundary",
                proxy=self.proxy,
                connect_timeout=self.connect_timeout,
                receive_timeout=self.receive_timeout,
            )
        else:
            communicate = edge_tts.Communicate(
                text=text,
                voice=selected_voice,
                rate=selected_rate,
                pitch=selected_pitch,
                volume=selected_volume,
                boundary="WordBoundary" if boundary == "WordBoundary" else "SentenceBoundary",
                proxy=self.proxy,
                connect_timeout=self.connect_timeout,
                receive_timeout=self.receive_timeout,
            )

        audio_chunks: List[bytes] = []
        word_boundaries: List[WordBoundary] = []

        async for chunk in communicate.stream():
            chunk_type = chunk.get("type")
            if chunk_type == "audio":
                data = chunk.get("data", b"")
                if data:
                    audio_chunks.append(data)
            elif chunk_type in ("WordBoundary", "SentenceBoundary"):
                wb = WordBoundary.from_edge_chunk(chunk)
                word_boundaries.append(wb)

        raw_mp3_bytes = b"".join(audio_chunks)
        if not raw_mp3_bytes:
            raise RuntimeError("Edge-TTS returned no audio data. Verify network connectivity and parameters.")

        # Estimate duration
        calculated_duration = 0.0
        if word_boundaries:
            calculated_duration = round(word_boundaries[-1].end, 3)

        # Handle WAV format conversion if requested
        final_audio_bytes = raw_mp3_bytes
        if target_format == AudioFormat.WAV:
            final_audio_bytes = _convert_mp3_bytes_to_wav(
                raw_mp3_bytes,
                sample_rate=sample_rate,
            )
            # If duration was 0, calculate from WAV header
            if calculated_duration <= 0 and len(final_audio_bytes) > 44:
                import wave

                try:
                    with wave.open(io.BytesIO(final_audio_bytes), "rb") as wf:
                        frames = wf.getnframes()
                        rate_val = wf.getframerate()
                        calculated_duration = round(frames / float(rate_val), 3)
                except Exception:
                    pass

        # If duration is still zero, estimate from MP3 byte rate (~48kbps = 6000 bytes/sec)
        if calculated_duration <= 0 and raw_mp3_bytes:
            calculated_duration = round(len(raw_mp3_bytes) / 6000.0, 3)

        result = TTSResult(
            audio_bytes=final_audio_bytes,
            format=target_format.value,
            duration=calculated_duration,
            voice=selected_voice,
            rate=selected_rate,
            pitch=selected_pitch,
            volume=selected_volume,
            word_boundaries=word_boundaries,
            sample_rate=sample_rate if target_format == AudioFormat.WAV else 24000,
            channels=1,
            text=text,
            is_ssml=input_is_ssml,
        )

        if output_path:
            result.save(output_path)

        return result

    def synthesize_sync(
        self,
        text: str,
        voice: Optional[str] = None,
        rate: Optional[Union[str, float]] = None,
        pitch: Optional[Union[str, float, int]] = None,
        volume: Optional[Union[str, float]] = None,
        format: Union[str, AudioFormat] = AudioFormat.MP3,
        output_path: Optional[Union[str, Path]] = None,
        boundary: str = "WordBoundary",
        sample_rate: int = 24000,
    ) -> TTSResult:
        """Synchronous wrapper for synthesize."""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            import concurrent.futures

            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(
                    asyncio.run,
                    self.synthesize(
                        text=text,
                        voice=voice,
                        rate=rate,
                        pitch=pitch,
                        volume=volume,
                        format=format,
                        output_path=output_path,
                        boundary=boundary,
                        sample_rate=sample_rate,
                    ),
                ).result()
        else:
            return asyncio.run(
                self.synthesize(
                    text=text,
                    voice=voice,
                    rate=rate,
                    pitch=pitch,
                    volume=volume,
                    format=format,
                    output_path=output_path,
                    boundary=boundary,
                    sample_rate=sample_rate,
                )
            )

    async def stream(
        self,
        text: str,
        voice: Optional[str] = None,
        rate: Optional[Union[str, float]] = None,
        pitch: Optional[Union[str, float, int]] = None,
        volume: Optional[Union[str, float]] = None,
        boundary: str = "WordBoundary",
    ) -> AsyncIterator[Dict[str, Any]]:
        """
        Stream audio chunks and boundary metadata as they arrive over the websocket.
        Yields dicts with 'type': 'audio' | 'WordBoundary' and corresponding payload.
        """
        import edge_tts

        selected_voice = voice or self.default_voice
        selected_rate = normalize_rate(rate) if rate is not None else self.default_rate
        selected_pitch = normalize_pitch(pitch) if pitch is not None else self.default_pitch
        selected_volume = normalize_volume(volume) if volume is not None else self.default_volume

        raw_text = strip_ssml(text) if is_ssml(text) else text
        communicate = edge_tts.Communicate(
            text=raw_text,
            voice=selected_voice,
            rate=selected_rate,
            pitch=selected_pitch,
            volume=selected_volume,
            boundary="WordBoundary" if boundary == "WordBoundary" else "SentenceBoundary",
            proxy=self.proxy,
            connect_timeout=self.connect_timeout,
            receive_timeout=self.receive_timeout,
        )

        async for chunk in communicate.stream():
            if chunk.get("type") == "audio":
                yield {"type": "audio", "data": chunk.get("data", b"")}
            elif chunk.get("type") in ("WordBoundary", "SentenceBoundary"):
                wb = WordBoundary.from_edge_chunk(chunk)
                yield {"type": "boundary", "boundary": wb, "data": chunk}


def _convert_mp3_bytes_to_wav(mp3_bytes: bytes, sample_rate: int = 24000) -> bytes:
    """
    Convert in-memory MP3 audio bytes to 16-bit PCM WAV.
    Attempts FFmpeg CLI first, then pydub, then soundfile.
    """
    # 1. Try ffmpeg CLI
    ffmpeg_exe = shutil.which("ffmpeg")
    if ffmpeg_exe:
        try:
            cmd = [
                ffmpeg_exe,
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-i",
                "pipe:0",
                "-ar",
                str(sample_rate),
                "-ac",
                "1",
                "-f",
                "wav",
                "-c:a",
                "pcm_s16le",
                "pipe:1",
            ]
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            stdout, stderr = proc.communicate(input=mp3_bytes, timeout=15)
            if proc.returncode == 0 and stdout:
                return stdout
            logger.warning(f"FFmpeg stdout empty or error: {stderr.decode(errors='replace')}")
        except Exception as e:
            logger.warning(f"FFmpeg piped conversion failed ({e}), falling back to pydub/soundfile.")

    # 2. Try pydub
    try:
        from pydub import AudioSegment

        seg = AudioSegment.from_file(io.BytesIO(mp3_bytes), format="mp3")
        seg = seg.set_frame_rate(sample_rate).set_channels(1).set_sample_width(2)
        out_buf = io.BytesIO()
        seg.export(out_buf, format="wav")
        return out_buf.getvalue()
    except Exception as e:
        logger.debug(f"Pydub conversion unavailable or failed: {e}")

    # 3. Try soundfile + imageio_ffmpeg
    try:
        import imageio_ffmpeg
        ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as in_f:
            in_f.write(mp3_bytes)
            in_path = in_f.name
        out_path = in_path.replace(".mp3", ".wav")
        try:
            subprocess.run(
                [ffmpeg_bin, "-y", "-i", in_path, "-ar", str(sample_rate), "-ac", "1", out_path],
                capture_output=True,
                check=True,
                timeout=15,
            )
            with open(out_path, "rb") as f:
                return f.read()
        finally:
            for p in (in_path, out_path):
                if os.path.exists(p):
                    try:
                        os.unlink(p)
                    except OSError:
                        pass
    except Exception as e:
        logger.error(f"All WAV conversion methods failed ({e}). Returning raw MP3 bytes.")

    return mp3_bytes


# Global default client instance
_default_client: Optional[EdgeTTSClient] = None


def get_edge_tts_client(default_voice: str = "en-US-JennyNeural") -> EdgeTTSClient:
    """Get or create singleton EdgeTTSClient instance."""
    global _default_client
    if _default_client is None:
        _default_client = EdgeTTSClient(default_voice=default_voice)
    return _default_client


async def speak(
    text: str,
    voice: Optional[str] = None,
    output_path: Optional[Union[str, Path]] = None,
    format: str = "mp3",
    rate: Union[str, float] = "+0%",
    pitch: Union[str, float, int] = "+0Hz",
    volume: Union[str, float] = "+0%",
) -> TTSResult:
    """Convenience async helper to synthesize speech."""
    client = get_edge_tts_client()
    return await client.synthesize(
        text=text,
        voice=voice,
        output_path=output_path,
        format=format,
        rate=rate,
        pitch=pitch,
        volume=volume,
    )


def speak_sync(
    text: str,
    voice: Optional[str] = None,
    output_path: Optional[Union[str, Path]] = None,
    format: str = "mp3",
    rate: Union[str, float] = "+0%",
    pitch: Union[str, float, int] = "+0Hz",
    volume: Union[str, float] = "+0%",
) -> TTSResult:
    """Convenience synchronous helper to synthesize speech."""
    client = get_edge_tts_client()
    return client.synthesize_sync(
        text=text,
        voice=voice,
        output_path=output_path,
        format=format,
        rate=rate,
        pitch=pitch,
        volume=volume,
    )
