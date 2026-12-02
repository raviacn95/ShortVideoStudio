"""AI Platform — unified reusable codebase for LLMs, agents, video, automation, RAG, and more."""

__version__ = "1.0.0"


def llm():
    """Get a configured LLM router instance."""
    from ai_platform.llm.router import LLMRouter
    return LLMRouter()


def rag():
    """Get a configured RAG retrieval engine."""
    from ai_platform.rag.retrieval.engine import RAGEngine
    return RAGEngine()


def tts():
    """Get the unified TTS engine."""
    from ai_platform.video.tts.engine import TTSEngine
    return TTSEngine()


def video():
    """Get the video pipeline bridge."""
    from ai_platform.video.pipeline_bridge import VideoPipeline
    return VideoPipeline()
