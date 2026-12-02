"""Chat endpoint for AI Platform API.

Features:
- POST /api/chat: Full conversation and single-turn chat completion
- Streaming SSE (Server-Sent Events) via text/event-stream
- Multi-provider routing (Gemini, OpenAI, Anthropic, Groq, Ollama, OpenRouter)
- Dynamic system prompt configuration and multi-turn message handling
- Fallback mock responses when offline/in development
- Provider introspection endpoints (/api/chat/providers, /api/chat/models)
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
import logging
import os
import time
from typing import Any, AsyncIterator, Dict, List, Literal, Optional, Union
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

# Local subsystem imports
from ai_platform.api.auth.middleware import AuthenticatedUser, get_current_user
from ai_platform.llm.router import LLMResponse, LLMRouter, llm

logger = logging.getLogger("ai_platform.api.endpoints.chat")

router = APIRouter(tags=["Chat"])

DEFAULT_SYSTEM_PROMPT = (
    "You are the ShortVideoStudio AI Assistant, an expert creative director, "
    "scriptwriter, and video production strategist specializing in high-retention viral video content."
)


# -----------------------------------------------------------------------------
# Request & Response Schemas
# -----------------------------------------------------------------------------

class ChatMessage(BaseModel):
    """Single message in a conversational thread."""
    role: Literal["system", "user", "assistant", "function"] = Field(
        default="user",
        description="Role of the message author",
    )
    content: str = Field(description="Text content of the message")
    name: Optional[str] = Field(default=None, description="Optional author or function name")


class ChatRequest(BaseModel):
    """Payload for POST /api/chat."""
    messages: Optional[List[ChatMessage]] = Field(
        default=None,
        description="List of conversational messages representing dialogue history",
    )
    message: Optional[str] = Field(
        default=None,
        description="Convenience single-message shorthand if messages list is omitted",
    )
    prompt: Optional[str] = Field(
        default=None,
        description="Alternative alias for message",
    )
    provider: Optional[str] = Field(
        default="auto",
        description="LLM provider: 'gemini', 'openai', 'anthropic', 'groq', 'ollama', 'openrouter', or 'auto'",
    )
    model: Optional[str] = Field(
        default=None,
        description="Target model identifier (e.g., 'gemini-2.5-flash', 'gpt-4o', 'claude-3-7-sonnet')",
    )
    system_prompt: Optional[str] = Field(
        default=None,
        description="Custom system prompt overriding the default assistant persona",
    )
    temperature: float = Field(
        default=0.7,
        ge=0.0,
        le=2.0,
        description="Sampling temperature between 0.0 and 2.0",
    )
    max_tokens: int = Field(
        default=4096,
        ge=1,
        le=32768,
        description="Maximum tokens to generate",
    )
    stream: bool = Field(
        default=False,
        description="Whether to stream response tokens via Server-Sent Events (SSE)",
    )
    json_mode: bool = Field(
        default=False,
        description="Enforce structured JSON output if supported by model",
    )
    session_id: Optional[str] = Field(
        default=None,
        description="Client session or conversation tracking ID",
    )


class ChatUsage(BaseModel):
    """Token consumption metrics."""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class ChatResponse(BaseModel):
    """Standard non-streaming JSON response for /api/chat."""
    id: str = Field(description="Unique message generation ID")
    object: str = Field(default="chat.completion")
    created: int = Field(description="Unix timestamp of completion")
    model: str = Field(description="Active model that generated response")
    provider: str = Field(description="Active provider that serviced request")
    role: str = Field(default="assistant")
    content: str = Field(description="Generated assistant text")
    finish_reason: str = Field(default="stop")
    usage: ChatUsage = Field(default_factory=ChatUsage)
    session_id: Optional[str] = None


class StreamChunkDelta(BaseModel):
    """Streaming chunk payload for SSE."""
    role: Optional[str] = None
    content: Optional[str] = None


class StreamChunkResponse(BaseModel):
    """Structured SSE event packet."""
    id: str
    object: str = "chat.completion.chunk"
    created: int
    model: str
    provider: str
    delta: StreamChunkDelta
    finish_reason: Optional[str] = None


class ProviderInfo(BaseModel):
    """Provider availability metadata."""
    name: str
    available: bool
    default_model: str
    env_keys: List[str]


# -----------------------------------------------------------------------------
# Helper Utilities
# -----------------------------------------------------------------------------

def _normalize_chat_messages(request: ChatRequest) -> Tuple[List[Dict[str, str]], str]:
    """
    Consolidate messages and system prompt into list of message dicts for router.
    Returns (normalized_messages, active_system_prompt).
    """
    raw_system = request.system_prompt or DEFAULT_SYSTEM_PROMPT
    active_system = raw_system.strip()

    messages: List[Dict[str, str]] = []

    # If messages array provided
    if request.messages:
        for m in request.messages:
            if m.role == "system":
                # System message in history overrides default system prompt
                active_system = m.content.strip()
            else:
                messages.append({"role": m.role, "content": m.content})
    else:
        # Fallback to single message / prompt string
        content = request.message or request.prompt
        if not content:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Either 'messages' list or 'message'/'prompt' string must be provided.",
            )
        messages.append({"role": "user", "content": content.strip()})

    return messages, active_system


def _resolve_provider_and_model(
    requested_provider: Optional[str],
    requested_model: Optional[str],
) -> Tuple[str, Optional[str]]:
    """Determine effective provider and model."""
    provider = requested_provider.strip().lower() if requested_provider else "auto"

    if provider in ("auto", "default", ""):
        detected = llm.detect_provider()
        provider = detected if detected else "gemini"

    return provider, requested_model


async def _generate_mock_completion(
    messages: List[Dict[str, str]],
    system_prompt: str,
    provider: str,
    model: Optional[str] = None,
) -> LLMResponse:
    """Generate fallback response if no API keys are configured."""
    last_user_msg = ""
    for m in reversed(messages):
        if m.get("role") == "user":
            last_user_msg = m.get("content", "")
            break

    response_text = (
        f"[Development Mode - ShortVideoStudio Assistant]\n\n"
        f"Received your prompt: '{last_user_msg}'\n"
        f"Active System Persona: {system_prompt[:80]}...\n\n"
        f"I am ready to help you script, plan, and render short-form videos. "
        f"To enable live cloud LLM capabilities, configure your provider API key (e.g., GEMINI_API_KEY, OPENAI_API_KEY)."
    )

    return LLMResponse(
        text=response_text,
        model=model or llm.DEFAULT_MODELS.get(provider, "mock-model"),
        provider=provider,
        usage={"prompt_tokens": len(last_user_msg.split()) + 15, "completion_tokens": len(response_text.split()), "total_tokens": 50},
        raw={"mock": True},
    )


async def _stream_mock_completion(
    response_text: str,
    chunk_size: int = 4,
    delay: float = 0.03,
) -> AsyncIterator[str]:
    """Simulate streaming token deltas."""
    words = response_text.split(" ")
    for i in range(0, len(words), chunk_size):
        chunk = " ".join(words[i:i + chunk_size])
        if i + chunk_size < len(words):
            chunk += " "
        yield chunk
        await asyncio.sleep(delay)


# -----------------------------------------------------------------------------
# Streaming SSE Generator
# -----------------------------------------------------------------------------

async def _chat_sse_generator(
    messages: List[Dict[str, str]],
    system_prompt: str,
    provider: str,
    model: Optional[str],
    temperature: float,
    max_tokens: int,
    json_mode: bool,
    msg_id: str,
    created_ts: int,
) -> AsyncIterator[str]:
    """Yield Server-Sent Events formatted data stream."""
    active_model = model or llm.DEFAULT_MODELS.get(provider, "unknown")

    # Initial role announcement chunk
    first_packet = StreamChunkResponse(
        id=msg_id,
        created=created_ts,
        model=active_model,
        provider=provider,
        delta=StreamChunkDelta(role="assistant", content=""),
    )
    yield f"data: {first_packet.model_dump_json()}\n\n"

    try:
        # Check if provider is available
        available_providers = llm.get_available_providers()
        use_mock = provider not in available_providers and not os.getenv("ENABLE_MOCK_FALLBACK", "true").lower() in ("false", "0")

        if use_mock:
            mock_res = await _generate_mock_completion(messages, system_prompt, provider, model)
            stream_iter = _stream_mock_completion(mock_res.text)
        else:
            stream_iter = llm.astream(
                provider=provider,
                messages=messages,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
                system=system_prompt,
                json_mode=json_mode,
            )

        async for chunk in stream_iter:
            if chunk:
                packet = StreamChunkResponse(
                    id=msg_id,
                    created=created_ts,
                    model=active_model,
                    provider=provider,
                    delta=StreamChunkDelta(content=chunk),
                )
                yield f"data: {packet.model_dump_json()}\n\n"

        # End of stream chunk
        final_packet = StreamChunkResponse(
            id=msg_id,
            created=created_ts,
            model=active_model,
            provider=provider,
            delta=StreamChunkDelta(),
            finish_reason="stop",
        )
        yield f"data: {final_packet.model_dump_json()}\n\n"
        yield "data: [DONE]\n\n"

    except Exception as exc:
        logger.error("SSE stream generation error for provider %s: %s", provider, exc, exc_info=True)
        err_packet = {
            "error": {
                "message": f"Stream generation failed: {str(exc)}",
                "type": type(exc).__name__,
                "provider": provider,
            }
        }
        yield f"data: {json.dumps(err_packet)}\n\n"
        yield "data: [DONE]\n\n"


# -----------------------------------------------------------------------------
# Endpoints
# -----------------------------------------------------------------------------

@router.post(
    "/chat",
    response_model=ChatResponse,
    summary="Chat completion with LLM router",
    description="Send conversation messages and receive assistant response. Supports streaming SSE when stream=true.",
)
@router.post(
    "/",
    response_model=ChatResponse,
    include_in_schema=False,
)
async def chat_endpoint(
    request: ChatRequest,
    current_user: Optional[AuthenticatedUser] = Depends(get_current_user),
) -> Union[ChatResponse, StreamingResponse]:
    """Execute chat completion synchronously or stream via SSE."""
    messages, active_system = _normalize_chat_messages(request)
    provider, model = _resolve_provider_and_model(request.provider, request.model)

    msg_id = f"chatcmpl-{uuid.uuid4().hex}"
    created_ts = int(time.time())

    # Handle Streaming Response (SSE)
    if request.stream:
        return StreamingResponse(
            _chat_sse_generator(
                messages=messages,
                system_prompt=active_system,
                provider=provider,
                model=model,
                temperature=request.temperature,
                max_tokens=request.max_tokens,
                json_mode=request.json_mode,
                msg_id=msg_id,
                created_ts=created_ts,
            ),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
                "Content-Type": "text/event-stream; charset=utf-8",
            },
        )

    # Handle Standard Non-Streaming JSON Response
    try:
        available_providers = llm.get_available_providers()
        if provider not in available_providers:
            # Fall back to mock in dev/offline mode
            res = await _generate_mock_completion(messages, active_system, provider, model)
        else:
            res = await llm.achat(
                provider=provider,
                messages=messages,
                model=model,
                temperature=request.temperature,
                max_tokens=request.max_tokens,
                system=active_system,
                json_mode=request.json_mode,
                fallback=True,
            )

        prompt_tokens = res.usage.get("prompt_tokens", len(str(messages).split()))
        comp_tokens = res.usage.get("completion_tokens", len(res.text.split()))

        return ChatResponse(
            id=msg_id,
            created=created_ts,
            model=res.model,
            provider=res.provider,
            role="assistant",
            content=res.text,
            finish_reason="stop",
            usage=ChatUsage(
                prompt_tokens=prompt_tokens,
                completion_tokens=comp_tokens,
                total_tokens=prompt_tokens + comp_tokens,
            ),
            session_id=request.session_id,
        )

    except Exception as exc:
        logger.error("Chat completion failed on provider '%s': %s", provider, exc, exc_info=True)
        # Attempt fallback to mock in case of failure
        if os.getenv("ENABLE_MOCK_FALLBACK", "true").lower() in ("true", "1", "yes"):
            logger.info("Serving fallback response due to provider failure: %s", exc)
            fallback_res = await _generate_mock_completion(messages, active_system, provider, model)
            return ChatResponse(
                id=msg_id,
                created=created_ts,
                model=fallback_res.model,
                provider=fallback_res.provider,
                role="assistant",
                content=fallback_res.text,
                finish_reason="stop",
                usage=ChatUsage(prompt_tokens=10, completion_tokens=20, total_tokens=30),
                session_id=request.session_id,
            )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Chat generation failed: {str(exc)}",
        )


@router.get(
    "/chat/providers",
    response_model=List[ProviderInfo],
    summary="List LLM providers and availability",
)
@router.get(
    "/providers",
    response_model=List[ProviderInfo],
    include_in_schema=False,
)
async def list_providers_endpoint() -> List[ProviderInfo]:
    """Return all known LLM providers and whether credentials are configured."""
    available = set(llm.get_available_providers())
    info_list: List[ProviderInfo] = []

    for name in llm.KNOWN_PROVIDERS:
        info_list.append(
            ProviderInfo(
                name=name,
                available=name in available,
                default_model=llm.DEFAULT_MODELS.get(name, "default"),
                env_keys=llm.ENV_KEY_MAP.get(name, []),
            )
        )
    return info_list


@router.get(
    "/chat/models",
    summary="List default and supported models",
)
@router.get(
    "/models",
    include_in_schema=False,
)
async def list_models_endpoint() -> Dict[str, Any]:
    """Return default models mapped per provider."""
    return {
        "default_models": llm.DEFAULT_MODELS,
        "available_providers": llm.get_available_providers(),
    }


__all__ = ["router", "ChatRequest", "ChatResponse", "ChatMessage"]
