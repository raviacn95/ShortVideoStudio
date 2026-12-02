"""Whisper speech-to-text package."""

from ai_platform.speech.whisper.transcriber import (
    LanguageDetectionResult,
    Segment,
    SubtitleFormat,
    TranscriberBackend,
    TranscriptionResult,
    WhisperTranscriber,
    WordTimestamp,
    get_transcriber,
    preprocess_audio,
    transcribe,
    transcribe_to_srt,
)

__all__ = [
    "LanguageDetectionResult",
    "Segment",
    "SubtitleFormat",
    "TranscriberBackend",
    "TranscriptionResult",
    "WhisperTranscriber",
    "WordTimestamp",
    "get_transcriber",
    "preprocess_audio",
    "transcribe",
    "transcribe_to_srt",
]
