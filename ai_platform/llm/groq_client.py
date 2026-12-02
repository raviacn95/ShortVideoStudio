"""
Dedicated Groq client for AI Platform.

Features:
- Chat completions powered by ultra-fast Groq LPU inference.
- First-class support for Llama 3.3 70B (`llama-3.3-70b-versatile`) and Mixtral (`mixtral-8x7b-32768`).
- JSON mode enforcement and automatic prompt compliance (ensures 'json' keyword is in prompt).
- Robust JSON extraction, parsing, and optional Pydantic schema validation.
- Sync and async chat completions and text generation.
- Sync and async token streaming (`stream_chat` and `stream_chat_text`).
- Automatic retry mechanism with jittered exponential backoff for rate limits (429) and transient errors.
- Lazy import of the `groq` SDK so the module can be safely loaded without runtime dependencies.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Coroutine, Iterator
from dataclasses import dataclass, field
import json
import logging
import os
import random
import re
import time
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    TypeVar,
)

if TYPE_CHECKING:
    import groq
    from groq import AsyncGroq, Groq
    from groq.types.chat import ChatCompletion, ChatCompletionChunk

logger = logging.getLogger("ai_platform.llm.groq_client")

T = TypeVar("T")


# ============================================================================
# Model Constants & Aliases
# ============================================================================

class GroqModel:
    """Common model identifiers available on the Groq API."""

    # Primary requested models
    LLAMA_3_3_70B = "llama-3.3-70b-versatile"
    LLAMA_3_3_70B_SPECDEC = "llama-3.3-70b-specdec"
    MIXTRAL_8X7B = "mixtral-8x7b-32768"

    # Additional high-performance models
    LLAMA_3_1_70B = "llama-3.1-70b-versatile"
    LLAMA_3_1_8B = "llama-3.1-8b-instant"
    LLAMA_3_70B = "llama3-70b-8192"
    LLAMA_3_8B = "llama3-8b-8192"
    GEMMA_2_9B = "gemma2-9b-it"
    DEEPSEEK_R1_DISTILL_70B = "deepseek-r1-distill-llama-70b"


MODEL_ALIASES: dict[str, str] = {
    # Llama 3.3 70B aliases
    "llama-3.3": GroqModel.LLAMA_3_3_70B,
    "llama3.3": GroqModel.LLAMA_3_3_70B,
    "llama-3.3-70b": GroqModel.LLAMA_3_3_70B,
    "llama3.3-70b": GroqModel.LLAMA_3_3_70B,
    "llama-70b": GroqModel.LLAMA_3_3_70B,
    "llama-3.3-70b-versatile": GroqModel.LLAMA_3_3_70B,
    # Mixtral aliases
    "mixtral": GroqModel.MIXTRAL_8X7B,
    "mixtral-8x7b": GroqModel.MIXTRAL_8X7B,
    "mixtral-8x7b-32768": GroqModel.MIXTRAL_8X7B,
    # Llama 3.1 aliases
    "llama-3.1": GroqModel.LLAMA_3_1_70B,
    "llama-3.1-70b": GroqModel.LLAMA_3_1_70B,
    "llama-3.1-8b": GroqModel.LLAMA_3_1_8B,
    "llama-8b": GroqModel.LLAMA_3_1_8B,
    # DeepSeek aliases
    "deepseek-r1": GroqModel.DEEPSEEK_R1_DISTILL_70B,
    "deepseek-r1-70b": GroqModel.DEEPSEEK_R1_DISTILL_70B,
    "deepseek": GroqModel.DEEPSEEK_R1_DISTILL_70B,
}


def resolve_model(model: str | None) -> str:
    """
    Resolve model alias to official Groq model ID.
    Defaults to Llama 3.3 70B if none provided.
    """
    if not model:
        return GroqModel.LLAMA_3_3_70B
    normalized = model.strip()
    return MODEL_ALIASES.get(normalized.lower(), normalized)


# ============================================================================
# Lazy Groq SDK Import
# ============================================================================

_groq_module: Any = None


def get_groq_module() -> Any:
    """
    Lazily import and cache the official `groq` SDK module.
    Raises ImportError with user-friendly instructions if not installed.
    """
    global _groq_module
    if _groq_module is None:
        try:
            import groq

            _groq_module = groq
        except ImportError as err:
            raise ImportError(
                "The 'groq' package is required to use GroqClient. "
                "Install it using: pip install groq"
            ) from err
    return _groq_module


def is_groq_available() -> bool:
    """Return True if the `groq` package is installed and importable."""
    try:
        get_groq_module()
        return True
    except ImportError:
        return False


# ============================================================================
# Retry Configuration & Logic
# ============================================================================

@dataclass
class GroqRetryConfig:
    """Configuration for retry and exponential backoff."""

    max_retries: int = 3
    initial_delay: float = 1.0
    backoff_factor: float = 2.0
    max_delay: float = 30.0
    jitter: bool = True


def is_retriable_error(exc: Exception) -> bool:
    """
    Determine whether an exception is transient and should trigger a retry.
    Handles Groq SDK errors, HTTP status codes, and network exceptions.
    """
    # Check if groq module is loaded to inspect specific groq exception types
    try:
        groq_mod = get_groq_module()
        error_types = tuple(
            cls
            for name in (
                "RateLimitError",
                "APIConnectionError",
                "APITimeoutError",
                "InternalServerError",
            )
            if (cls := getattr(groq_mod, name, None)) and isinstance(cls, type)
        )
        if error_types and isinstance(exc, error_types):
            return True

        status_error_cls = getattr(groq_mod, "APIStatusError", None)
        if status_error_cls and isinstance(status_error_cls, type) and isinstance(exc, status_error_cls):
            if getattr(exc, "status_code", None) in (429, 500, 502, 503, 504):
                return True
    except Exception:
        pass

    # Status code inspection
    status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    if status in (429, 500, 502, 503, 504):
        return True

    # Standard python socket and connection errors
    if isinstance(exc, (ConnectionError, TimeoutError, asyncio.TimeoutError)):
        return True

    # Check error message strings for rate limit or server error keywords
    msg = str(exc).lower()
    retriable_phrases = (
        "rate limit",
        "rate_limit",
        "too many requests",
        "429",
        "connection reset",
        "connection refused",
        "service unavailable",
        "gateway timeout",
        "502",
        "503",
        "504",
        "timeout",
    )
    if any(phrase in msg for phrase in retriable_phrases):
        return True

    return False


def get_retry_delay(
    exc: Exception,
    attempt: int,
    config: GroqRetryConfig,
) -> float:
    """
    Compute sleep delay for retry, taking into account any 'retry-after' headers
    or exponential backoff with random jitter.
    """
    # Check for HTTP Retry-After header
    retry_after: float | None = None
    response = getattr(exc, "response", None)
    if response is not None:
        headers = getattr(response, "headers", None)
        if headers:
            raw_val = headers.get("retry-after") or headers.get("Retry-After")
            if raw_val:
                try:
                    retry_after = float(raw_val)
                except (ValueError, TypeError):
                    pass

    if hasattr(exc, "retry_after"):
        try:
            retry_after = float(getattr(exc, "retry_after"))
        except (ValueError, TypeError):
            pass

    if retry_after is not None and retry_after > 0:
        return min(config.max_delay, retry_after)

    # Exponential backoff: initial_delay * (backoff_factor ** attempt)
    base_delay = config.initial_delay * (config.backoff_factor**attempt)
    if config.jitter:
        jitter_val = random.uniform(0.0, 0.5 * config.initial_delay)
        base_delay += jitter_val

    return min(config.max_delay, base_delay)


def execute_with_retry_sync(
    func: Callable[[], T],
    config: GroqRetryConfig,
) -> T:
    """Execute a synchronous callable with exponential backoff retry."""
    last_exc: Exception | None = None
    for attempt in range(config.max_retries + 1):
        try:
            return func()
        except Exception as exc:
            last_exc = exc
            if attempt >= config.max_retries or not is_retriable_error(exc):
                raise
            delay = get_retry_delay(exc, attempt, config)
            logger.warning(
                "Groq API call failed (%s: %s). Retrying in %.2fs (attempt %d/%d)...",
                type(exc).__name__,
                exc,
                delay,
                attempt + 1,
                config.max_retries,
            )
            time.sleep(delay)

    if last_exc:
        raise last_exc
    raise RuntimeError("Retry loop exhausted without result or exception.")


async def execute_with_retry_async(
    coro_fn: Callable[[], Coroutine[Any, Any, T]],
    config: GroqRetryConfig,
) -> T:
    """Execute an asynchronous callable with exponential backoff retry."""
    last_exc: Exception | None = None
    for attempt in range(config.max_retries + 1):
        try:
            return await coro_fn()
        except Exception as exc:
            last_exc = exc
            if attempt >= config.max_retries or not is_retriable_error(exc):
                raise
            delay = get_retry_delay(exc, attempt, config)
            logger.warning(
                "Groq async API call failed (%s: %s). Retrying in %.2fs (attempt %d/%d)...",
                type(exc).__name__,
                exc,
                delay,
                attempt + 1,
                config.max_retries,
            )
            await asyncio.sleep(delay)

    if last_exc:
        raise last_exc
    raise RuntimeError("Retry loop exhausted without result or exception.")


# ============================================================================
# Message Formatting & JSON Helpers
# ============================================================================

@dataclass
class ChatMessage:
    """Represents a chat message."""

    role: str
    content: str
    name: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {"role": self.role, "content": self.content}
        if self.name:
            data["name"] = self.name
        return data


def normalize_messages(
    messages: str | list[dict[str, Any] | ChatMessage | Any],
    system: str | None = None,
    json_mode: bool = False,
) -> list[dict[str, Any]]:
    """
    Convert flexible message inputs into Groq-compliant list of message dictionaries.

    If `json_mode` is enabled, Groq strictly enforces that the string 'json'
    appears somewhere in the prompt/system message. This helper ensures compliance.
    """
    formatted: list[dict[str, Any]] = []

    if system:
        formatted.append({"role": "system", "content": system})

    if isinstance(messages, str):
        formatted.append({"role": "user", "content": messages})
    elif isinstance(messages, list):
        for msg in messages:
            if isinstance(msg, ChatMessage):
                formatted.append(msg.to_dict())
            elif isinstance(msg, dict):
                formatted.append(dict(msg))
            else:
                formatted.append({"role": "user", "content": str(msg)})
    else:
        formatted.append({"role": "user", "content": str(messages)})

    # Groq JSON mode requirement: the prompt MUST contain the word 'json'
    if json_mode:
        has_json = any("json" in str(m.get("content", "")).lower() for m in formatted)
        if not has_json:
            system_msg = next((m for m in formatted if m.get("role") == "system"), None)
            if system_msg is not None:
                system_msg["content"] = (
                    f"{system_msg['content']}\n\nYou must respond with valid JSON."
                )
            else:
                formatted.insert(
                    0,
                    {
                        "role": "system",
                        "content": "You are a helpful assistant. You must respond with valid JSON.",
                    },
                )

    return formatted


def extract_json(text: str) -> Any:
    """
    Extract and parse JSON from a model output string.
    Handles raw JSON, markdown-wrapped JSON code fences, and surrounding prose.
    """
    cleaned = text.strip()

    # 1. Direct JSON parse
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # 2. Extract from markdown code block ```json ... ```
    match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned, re.IGNORECASE)
    if match:
        candidate = match.group(1).strip()
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass

    # 3. Search for outermost object braces { ... }
    first_brace = cleaned.find("{")
    last_brace = cleaned.rfind("}")
    if first_brace != -1 and last_brace > first_brace:
        candidate = cleaned[first_brace : last_brace + 1]
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass

    # 4. Search for outermost array brackets [ ... ]
    first_bracket = cleaned.find("[")
    last_bracket = cleaned.rfind("]")
    if first_bracket != -1 and last_bracket > first_bracket:
        candidate = cleaned[first_bracket : last_bracket + 1]
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass

    raise ValueError(
        f"Could not parse valid JSON from model response: {text[:200]}..."
    )


def validate_schema(data: Any, schema: type[Any] | None) -> Any:
    """Validate parsed JSON dictionary against an optional Pydantic or callable schema."""
    if schema is None:
        return data
    if hasattr(schema, "model_validate"):  # Pydantic v2
        return schema.model_validate(data)
    if hasattr(schema, "parse_obj"):  # Pydantic v1
        return schema.parse_obj(data)
    if callable(schema):
        return schema(data)
    return data


# ============================================================================
# Response Wrapper
# ============================================================================

@dataclass
class GroqResponse:
    """
    Structured response wrapper for Groq completions.
    Provides convenient access to content, usage, and JSON parsing,
    while proxying other attributes to the underlying Groq completion object.
    """

    content: str
    role: str = "assistant"
    model: str = ""
    finish_reason: str | None = None
    usage: dict[str, int] = field(default_factory=dict)
    raw: Any = None

    def json(self) -> Any:
        """Parse the response content as JSON."""
        return extract_json(self.content)

    def __str__(self) -> str:
        return self.content

    def __getattr__(self, item: str) -> Any:
        """Proxy unknown attribute accesses to the raw Groq completion object."""
        if self.raw is not None and hasattr(self.raw, item):
            return getattr(self.raw, item)
        raise AttributeError(f"'{type(self).__name__}' object has no attribute '{item}'")

    @classmethod
    def from_raw(cls, raw: Any) -> GroqResponse:
        """Construct GroqResponse from a raw SDK ChatCompletion."""
        content = ""
        role = "assistant"
        finish_reason = None

        if hasattr(raw, "choices") and raw.choices:
            choice = raw.choices[0]
            finish_reason = getattr(choice, "finish_reason", None)
            msg = getattr(choice, "message", None)
            if msg is not None:
                content = getattr(msg, "content", "") or ""
                role = getattr(msg, "role", "assistant")

        model = getattr(raw, "model", "")
        usage_dict: dict[str, int] = {}
        usage = getattr(raw, "usage", None)
        if usage:
            if isinstance(usage, dict):
                usage_dict = usage
            else:
                for key in (
                    "prompt_tokens",
                    "completion_tokens",
                    "total_tokens",
                    "prompt_time",
                    "completion_time",
                    "total_time",
                ):
                    val = getattr(usage, key, None)
                    if val is not None:
                        usage_dict[key] = val

        return cls(
            content=content,
            role=role,
            model=model,
            finish_reason=finish_reason,
            usage=usage_dict,
            raw=raw,
        )


# ============================================================================
# Dedicated Groq Client
# ============================================================================

class GroqClient:
    """
    Dedicated client for Groq LLMs.

    Features:
    - Lazy loading of the `groq` package.
    - Synchronous and Asynchronous execution.
    - Streaming support (sync & async generators).
    - JSON mode with automatic prompt enforcement and schema validation.
    - Configurable exponential backoff retry.
    - First-class support for Llama 3.3 70B and Mixtral 8x7B.
    """

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        default_model: str = GroqModel.LLAMA_3_3_70B,
        timeout: float = 60.0,
        max_retries: int = 3,
        retry_config: GroqRetryConfig | None = None,
        **client_kwargs: Any,
    ) -> None:
        self.api_key = api_key or os.environ.get("GROQ_API_KEY")
        self.base_url = base_url or os.environ.get("GROQ_BASE_URL")
        self.default_model = resolve_model(default_model)
        self.timeout = timeout
        self.client_kwargs = client_kwargs
        self.retry_config = retry_config or GroqRetryConfig(max_retries=max_retries)

        self._sync_client: Groq | None = None
        self._async_client: AsyncGroq | None = None

    def _ensure_api_key(self) -> str:
        """Validate presence of API key."""
        if not self.api_key:
            raise ValueError(
                "Groq API key not found. Please provide `api_key` or set "
                "the `GROQ_API_KEY` environment variable."
            )
        return self.api_key

    @property
    def sync_client(self) -> Groq:
        """Lazily initialize and return the synchronous `groq.Groq` client."""
        if self._sync_client is None:
            groq = get_groq_module()
            api_key = self._ensure_api_key()
            kwargs: dict[str, Any] = {
                "api_key": api_key,
                "timeout": self.timeout,
                "max_retries": 0,  # Handled by our dedicated retry logic
                **self.client_kwargs,
            }
            if self.base_url:
                kwargs["base_url"] = self.base_url
            self._sync_client = groq.Groq(**kwargs)
        return self._sync_client

    @property
    def async_client(self) -> AsyncGroq:
        """Lazily initialize and return the asynchronous `groq.AsyncGroq` client."""
        if self._async_client is None:
            groq = get_groq_module()
            api_key = self._ensure_api_key()
            kwargs: dict[str, Any] = {
                "api_key": api_key,
                "timeout": self.timeout,
                "max_retries": 0,  # Handled by our dedicated retry logic
                **self.client_kwargs,
            }
            if self.base_url:
                kwargs["base_url"] = self.base_url
            self._async_client = groq.AsyncGroq(**kwargs)
        return self._async_client

    # ------------------------------------------------------------------------
    # Synchronous Chat Completions
    # ------------------------------------------------------------------------

    def chat_completion(
        self,
        messages: str | list[dict[str, Any] | ChatMessage | Any],
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        top_p: float | None = None,
        stop: str | list[str] | None = None,
        stream: bool = False,
        json_mode: bool = False,
        response_format: dict[str, Any] | None = None,
        system: str | None = None,
        seed: int | None = None,
        **kwargs: Any,
    ) -> GroqResponse | Iterator[Any]:
        """
        Create a synchronous chat completion.

        Args:
            messages: Prompt string, list of dicts, or ChatMessage objects.
            model: Model name or alias (e.g. 'llama-3.3-70b', 'mixtral').
            temperature: Sampling temperature between 0 and 2.
            max_tokens: Maximum tokens to generate.
            top_p: Nucleus sampling factor.
            stop: Stop sequence or list of stop sequences.
            stream: Whether to stream tokens.
            json_mode: If True, forces JSON mode response format.
            response_format: Explicit response_format dict (e.g. {'type': 'json_object'}).
            system: Optional system prompt to prepend.
            seed: Optional integer seed for reproducible generation.
            **kwargs: Extra parameters passed to the Groq SDK.
        """
        is_json = json_mode or (
            response_format is not None and response_format.get("type") == "json_object"
        )
        if is_json:
            response_format = {"type": "json_object"}

        norm_messages = normalize_messages(messages, system=system, json_mode=is_json)
        target_model = resolve_model(model or self.default_model)

        call_kwargs: dict[str, Any] = {
            "model": target_model,
            "messages": norm_messages,
            "stream": stream,
            **kwargs,
        }
        if temperature is not None:
            call_kwargs["temperature"] = temperature
        if max_tokens is not None:
            call_kwargs["max_tokens"] = max_tokens
        if top_p is not None:
            call_kwargs["top_p"] = top_p
        if stop is not None:
            call_kwargs["stop"] = stop
        if response_format is not None:
            call_kwargs["response_format"] = response_format
        if seed is not None:
            call_kwargs["seed"] = seed

        def _invoke() -> Any:
            return self.sync_client.chat.completions.create(**call_kwargs)

        result = execute_with_retry_sync(_invoke, self.retry_config)

        if stream:
            return result
        return GroqResponse.from_raw(result)

    def chat(
        self,
        prompt: str,
        system: str | None = None,
        model: str | None = None,
        **kwargs: Any,
    ) -> str:
        """Convenience method: Send a prompt and return text content."""
        response = self.chat_completion(
            messages=prompt,
            system=system,
            model=model,
            stream=False,
            **kwargs,
        )
        assert isinstance(response, GroqResponse)
        return response.content

    def chat_json(
        self,
        messages: str | list[dict[str, Any] | ChatMessage | Any],
        schema: type[Any] | None = None,
        system: str | None = None,
        model: str | None = None,
        **kwargs: Any,
    ) -> Any:
        """
        Convenience method: Execute completion in JSON mode and return parsed JSON object.
        Optionally validates against a Pydantic model or callable schema.
        """
        response = self.chat_completion(
            messages=messages,
            system=system,
            model=model,
            json_mode=True,
            stream=False,
            **kwargs,
        )
        assert isinstance(response, GroqResponse)
        parsed = response.json()
        return validate_schema(parsed, schema)

    def stream_chat(
        self,
        messages: str | list[dict[str, Any] | ChatMessage | Any],
        model: str | None = None,
        **kwargs: Any,
    ) -> Iterator[Any]:
        """Stream raw completion chunks synchronously."""
        return self.chat_completion(
            messages=messages,
            model=model,
            stream=True,
            **kwargs,
        )  # type: ignore[return-value]

    def stream_chat_text(
        self,
        messages: str | list[dict[str, Any] | ChatMessage | Any],
        model: str | None = None,
        **kwargs: Any,
    ) -> Iterator[str]:
        """Stream generated text tokens synchronously."""
        stream = self.stream_chat(messages=messages, model=model, **kwargs)
        for chunk in stream:
            if getattr(chunk, "choices", None):
                choice = chunk.choices[0]
                delta = getattr(choice, "delta", None)
                if delta:
                    text = getattr(delta, "content", None)
                    if text:
                        yield text

    # ------------------------------------------------------------------------
    # Asynchronous Chat Completions
    # ------------------------------------------------------------------------

    async def achat_completion(
        self,
        messages: str | list[dict[str, Any] | ChatMessage | Any],
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        top_p: float | None = None,
        stop: str | list[str] | None = None,
        stream: bool = False,
        json_mode: bool = False,
        response_format: dict[str, Any] | None = None,
        system: str | None = None,
        seed: int | None = None,
        **kwargs: Any,
    ) -> GroqResponse | AsyncIterator[Any]:
        """
        Create an asynchronous chat completion.
        See `chat_completion` for argument descriptions.
        """
        is_json = json_mode or (
            response_format is not None and response_format.get("type") == "json_object"
        )
        if is_json:
            response_format = {"type": "json_object"}

        norm_messages = normalize_messages(messages, system=system, json_mode=is_json)
        target_model = resolve_model(model or self.default_model)

        call_kwargs: dict[str, Any] = {
            "model": target_model,
            "messages": norm_messages,
            "stream": stream,
            **kwargs,
        }
        if temperature is not None:
            call_kwargs["temperature"] = temperature
        if max_tokens is not None:
            call_kwargs["max_tokens"] = max_tokens
        if top_p is not None:
            call_kwargs["top_p"] = top_p
        if stop is not None:
            call_kwargs["stop"] = stop
        if response_format is not None:
            call_kwargs["response_format"] = response_format
        if seed is not None:
            call_kwargs["seed"] = seed

        async def _ainvoke() -> Any:
            return await self.async_client.chat.completions.create(**call_kwargs)

        result = await execute_with_retry_async(_ainvoke, self.retry_config)

        if stream:
            return result
        return GroqResponse.from_raw(result)

    async def achat(
        self,
        prompt: str,
        system: str | None = None,
        model: str | None = None,
        **kwargs: Any,
    ) -> str:
        """Asynchronous convenience method: Send a prompt and return text content."""
        response = await self.achat_completion(
            messages=prompt,
            system=system,
            model=model,
            stream=False,
            **kwargs,
        )
        assert isinstance(response, GroqResponse)
        return response.content

    async def achat_json(
        self,
        messages: str | list[dict[str, Any] | ChatMessage | Any],
        schema: type[Any] | None = None,
        system: str | None = None,
        model: str | None = None,
        **kwargs: Any,
    ) -> Any:
        """
        Asynchronous convenience method: Execute completion in JSON mode and return parsed JSON.
        Optionally validates against a schema.
        """
        response = await self.achat_completion(
            messages=messages,
            system=system,
            model=model,
            json_mode=True,
            stream=False,
            **kwargs,
        )
        assert isinstance(response, GroqResponse)
        parsed = response.json()
        return validate_schema(parsed, schema)

    async def astream_chat(
        self,
        messages: str | list[dict[str, Any] | ChatMessage | Any],
        model: str | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[Any]:
        """Stream raw completion chunks asynchronously."""
        stream = await self.achat_completion(
            messages=messages,
            model=model,
            stream=True,
            **kwargs,
        )
        return stream  # type: ignore[return-value]

    async def astream_chat_text(
        self,
        messages: str | list[dict[str, Any] | ChatMessage | Any],
        model: str | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        """Stream generated text tokens asynchronously."""
        stream = await self.astream_chat(messages=messages, model=model, **kwargs)
        async for chunk in stream:
            if getattr(chunk, "choices", None):
                choice = chunk.choices[0]
                delta = getattr(choice, "delta", None)
                if delta:
                    text = getattr(delta, "content", None)
                    if text:
                        yield text

    # ------------------------------------------------------------------------
    # Client Resource Management
    # ------------------------------------------------------------------------

    def close(self) -> None:
        """Close the underlying synchronous HTTP client."""
        if self._sync_client is not None:
            try:
                self._sync_client.close()
            except Exception:
                pass
            self._sync_client = None

    async def aclose(self) -> None:
        """Close the underlying asynchronous HTTP client."""
        if self._async_client is not None:
            try:
                await self._async_client.close()
            except Exception:
                pass
            self._async_client = None

    def __enter__(self) -> GroqClient:
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    async def __aenter__(self) -> GroqClient:
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.aclose()


# ============================================================================
# Module-level Convenience Functions & Singleton
# ============================================================================

_default_client: GroqClient | None = None


def get_client(**kwargs: Any) -> GroqClient:
    """
    Get or create a default GroqClient instance.
    If custom kwargs are passed, returns a new instance configured with them.
    """
    global _default_client
    if kwargs:
        return GroqClient(**kwargs)
    if _default_client is None:
        _default_client = GroqClient()
    return _default_client


def chat(
    prompt: str,
    system: str | None = None,
    model: str | None = None,
    **kwargs: Any,
) -> str:
    """Synchronous chat using default client."""
    return get_client().chat(prompt, system=system, model=model, **kwargs)


async def achat(
    prompt: str,
    system: str | None = None,
    model: str | None = None,
    **kwargs: Any,
) -> str:
    """Asynchronous chat using default client."""
    return await get_client().achat(prompt, system=system, model=model, **kwargs)


def chat_json(
    messages: str | list[dict[str, Any] | ChatMessage | Any],
    schema: type[Any] | None = None,
    system: str | None = None,
    model: str | None = None,
    **kwargs: Any,
) -> Any:
    """Synchronous JSON-mode chat using default client."""
    return get_client().chat_json(
        messages=messages,
        schema=schema,
        system=system,
        model=model,
        **kwargs,
    )


async def achat_json(
    messages: str | list[dict[str, Any] | ChatMessage | Any],
    schema: type[Any] | None = None,
    system: str | None = None,
    model: str | None = None,
    **kwargs: Any,
) -> Any:
    """Asynchronous JSON-mode chat using default client."""
    return await get_client().achat_json(
        messages=messages,
        schema=schema,
        system=system,
        model=model,
        **kwargs,
    )


__all__ = [
    "GroqClient",
    "GroqModel",
    "GroqResponse",
    "GroqRetryConfig",
    "ChatMessage",
    "MODEL_ALIASES",
    "resolve_model",
    "get_groq_module",
    "is_groq_available",
    "extract_json",
    "normalize_messages",
    "get_client",
    "chat",
    "achat",
    "chat_json",
    "achat_json",
]
