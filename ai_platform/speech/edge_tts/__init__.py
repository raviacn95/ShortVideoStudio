"""Edge-TTS speech synthesis package."""

from ai_platform.speech.edge_tts.client import (
    AudioFormat,
    EdgeTTSClient,
    SSMLBuilder,
    TTSResult,
    TTSVoice,
    WordBoundary,
    get_edge_tts_client,
    is_ssml,
    normalize_pitch,
    normalize_rate,
    normalize_volume,
    speak,
    speak_sync,
    strip_ssml,
)

__all__ = [
    "AudioFormat",
    "EdgeTTSClient",
    "SSMLBuilder",
    "TTSResult",
    "TTSVoice",
    "WordBoundary",
    "get_edge_tts_client",
    "is_ssml",
    "normalize_pitch",
    "normalize_rate",
    "normalize_volume",
    "speak",
    "speak_sync",
    "strip_ssml",
]
