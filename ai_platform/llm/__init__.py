"""LLM package — unified access to LLM providers and models."""

from ai_platform.llm.openai_client import (
    ChatResponse,
    EmbeddingResponse,
    OpenAIClient,
    ToolCall,
    UsageInfo,
)
from ai_platform.llm.gemini_client import (
    GeminiClient,
    GeminiModel,
    GeminiResponse,
    SafetyPreset,
    TokenCountResult,
    create_safety_settings,
    prepare_image_part,
    extract_json_string,
    get_gemini_client,
)

__all__ = [
    "OpenAIClient",
    "ChatResponse",
    "ToolCall",
    "UsageInfo",
    "EmbeddingResponse",
    "GeminiClient",
    "GeminiModel",
    "GeminiResponse",
    "SafetyPreset",
    "TokenCountResult",
    "create_safety_settings",
    "prepare_image_part",
    "extract_json_string",
    "get_gemini_client",
]
