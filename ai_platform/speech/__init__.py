"""AI Platform speech processing package.

Includes:
- edge_tts: Edge-TTS synthesis client, SSML builder, word boundaries
- whisper: Whisper transcription (lazy loaded), word timestamps, language detection
- audio_tools: Audio normalization (-14 LUFS), noise reduction, silence trim, format conversion, librosa spectral analysis, pyloudnorm
"""

from ai_platform.speech.edge_tts.client import (
    AudioFormat as TTSAudioFormat,
    EdgeTTSClient,
    SSMLBuilder,
    TTSResult,
    TTSVoice,
    WordBoundary,
    get_edge_tts_client,
    speak,
    speak_sync,
)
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
from ai_platform.speech.audio_tools.processor import (
    AudioProcessResult,
    AudioProcessor,
    LoudnessMetrics,
    SilenceTrimMetrics,
    SpectralAnalysisResult,
    analyze_audio,
    analyze_spectrum,
    concat_audio,
    concatenate_audio,
    convert_audio,
    convert_format,
    get_audio_processor,
    measure_loudness_pyloudnorm,
    normalize_audio,
    normalize_loudness_pyloudnorm,
    normalize_loudnorm_ffmpeg,
    reduce_audio_noise,
    reduce_noise,
    trim_audio_silence,
    trim_silence,
)

__all__ = [
    # Edge-TTS
    "TTSAudioFormat",
    "EdgeTTSClient",
    "SSMLBuilder",
    "TTSResult",
    "TTSVoice",
    "WordBoundary",
    "get_edge_tts_client",
    "speak",
    "speak_sync",
    # Whisper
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
    # Audio Tools
    "AudioProcessResult",
    "AudioProcessor",
    "LoudnessMetrics",
    "SilenceTrimMetrics",
    "SpectralAnalysisResult",
    "analyze_audio",
    "analyze_spectrum",
    "concat_audio",
    "concatenate_audio",
    "convert_audio",
    "convert_format",
    "get_audio_processor",
    "measure_loudness_pyloudnorm",
    "normalize_audio",
    "normalize_loudness_pyloudnorm",
    "normalize_loudnorm_ffmpeg",
    "reduce_audio_noise",
    "reduce_noise",
    "trim_audio_silence",
    "trim_silence",
]
