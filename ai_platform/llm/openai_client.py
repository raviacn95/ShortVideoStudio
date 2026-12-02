"""
Dedicated OpenAI client module for AI Platform.

Features:
- Chat completions (sync and async)
- Structured JSON outputs (via response_format or Pydantic models)
- Vision (file paths, web URLs, base64 data URIs, raw bytes, PIL Images)
- Streaming (sync and async generators yielding token deltas or full chunks)
- Function / tool calling (automatic schema inference, tool execution, and message formatting)
- Embeddings (sync and async, with automatic batching)
- Resilient exponential backoff retry with jitter and Retry-After header parsing
- Lazy import of the `openai` package (module can be imported safely even if `openai` is not yet installed)
"""

from __future__ import annotations

import asyncio
import base64
import inspect
import json
import logging
import mimetypes
import os
import random
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import (
    TYPE_CHECKING,
    Any,
    AsyncGenerator,
    Awaitable,
    Callable,
    Dict,
    Generator,
    Iterable,
    List,
    Literal,
    Mapping,
    Optional,
    Sequence,
    Type,
    TypeVar,
    Union,
)

if TYPE_CHECKING:
    import openai
    from openai import AsyncOpenAI, OpenAI
    from openai.types.chat import ChatCompletion, ChatCompletionChunk
    from openai.types import CreateEmbeddingResponse
    from pydantic import BaseModel

logger = logging.getLogger(__name__)

T = TypeVar("T")

# ---------------------------------------------------------------------------
# Lazy Import Helpers
# ---------------------------------------------------------------------------

_openai_module: Optional[Any] = None


def get_openai() -> Any:
    """
    Lazily imports and caches the 'openai' package.

    Raises:
        ImportError: If the 'openai' package is not installed.
    """
    global _openai_module
    if _openai_module is None:
        try:
            import openai  # type: ignore[import-not-found]

            _openai_module = openai
        except ImportError as err:
            raise ImportError(
                "The 'openai' Python package is required to use OpenAIClient. "
                "Install it using: pip install openai"
            ) from err
    return _openai_module


# ---------------------------------------------------------------------------
# Data Models & Response Wrappers
# ---------------------------------------------------------------------------


@dataclass
class UsageInfo:
    """Token usage summary for LLM or embedding requests."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

    @classmethod
    def from_raw(cls, raw: Any) -> Optional[UsageInfo]:
        if not raw:
            return None
        return cls(
            prompt_tokens=getattr(raw, "prompt_tokens", 0) or 0,
            completion_tokens=getattr(raw, "completion_tokens", 0) or 0,
            total_tokens=getattr(raw, "total_tokens", 0) or 0,
        )

    def to_dict(self) -> Dict[str, int]:
        return {
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
        }


@dataclass
class ToolCall:
    """Represents a model-generated function/tool call."""

    id: str
    name: str
    arguments: Dict[str, Any] = field(default_factory=dict)
    raw_arguments: str = "{}"

    @classmethod
    def from_raw(cls, raw_call: Any) -> ToolCall:
        call_id = getattr(raw_call, "id", "") or ""
        fn = getattr(raw_call, "function", None)
        fn_name = getattr(fn, "name", "") if fn else ""
        raw_args = getattr(fn, "arguments", "{}") if fn else "{}"
        parsed_args: Dict[str, Any] = {}
        if raw_args:
            try:
                parsed_args = json.loads(raw_args)
            except Exception:
                try:
                    parsed_args = extract_json(raw_args)
                except Exception:
                    parsed_args = {}
        return cls(
            id=call_id,
            name=fn_name,
            arguments=parsed_args,
            raw_arguments=raw_args,
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "type": "function",
            "function": {
                "name": self.name,
                "arguments": self.raw_arguments,
            },
        }


@dataclass
class ChatResponse:
    """Unified response object for chat completions."""

    content: str
    role: str = "assistant"
    finish_reason: Optional[str] = None
    tool_calls: List[ToolCall] = field(default_factory=list)
    usage: Optional[UsageInfo] = None
    model: str = ""
    id: str = ""
    parsed: Optional[Any] = None
    raw: Any = None

    @property
    def text(self) -> str:
        """Alias for content."""
        return self.content

    @property
    def has_tool_calls(self) -> bool:
        """True if the model generated one or more tool calls."""
        return len(self.tool_calls) > 0

    def to_message(self) -> Dict[str, Any]:
        """Converts response into OpenAI-compatible assistant message dict."""
        msg: Dict[str, Any] = {
            "role": self.role,
            "content": self.content if self.content else None,
        }
        if self.tool_calls:
            msg["tool_calls"] = [tc.to_dict() for tc in self.tool_calls]
        return msg

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "model": self.model,
            "role": self.role,
            "content": self.content,
            "finish_reason": self.finish_reason,
            "tool_calls": [tc.to_dict() for tc in self.tool_calls],
            "usage": self.usage.to_dict() if self.usage else None,
        }

    def __str__(self) -> str:
        return self.content


@dataclass
class EmbeddingResponse:
    """Response object for embeddings requests."""

    embeddings: List[List[float]]
    model: str = ""
    usage: Optional[UsageInfo] = None
    raw: Any = None

    @property
    def first(self) -> List[float]:
        """Returns the first embedding vector, or empty list if none."""
        if self.embeddings:
            return self.embeddings[0]
        return []

    def to_dict(self) -> Dict[str, Any]:
        return {
            "model": self.model,
            "embeddings": self.embeddings,
            "usage": self.usage.to_dict() if self.usage else None,
        }


# ---------------------------------------------------------------------------
# Utility Functions: JSON, Vision, Tools
# ---------------------------------------------------------------------------


def extract_json(text: str) -> Any:
    """
    Robustly extracts and parses JSON from model output text.
    Handles optional markdown code fences (```json ... ```) and whitespace.
    """
    cleaned = text.strip()
    match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned, re.IGNORECASE)
    if match:
        cleaned = match.group(1).strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # Fallback 1: match outermost JSON object { ... }
        first_brace = cleaned.find("{")
        last_brace = cleaned.rfind("}")
        if first_brace != -1 and last_brace > first_brace:
            candidate = cleaned[first_brace : last_brace + 1]
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                pass

        # Fallback 2: match outermost JSON array [ ... ]
        first_bracket = cleaned.find("[")
        last_bracket = cleaned.rfind("]")
        if first_bracket != -1 and last_bracket > first_bracket:
            candidate = cleaned[first_bracket : last_bracket + 1]
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                pass

        raise


def _detect_image_mime(data: Union[bytes, bytearray]) -> Optional[str]:
    """Detects image MIME type from magic header bytes."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"GIF87a") or data.startswith(b"GIF89a"):
        return "image/gif"
    if len(data) > 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def _file_to_data_url(path: Path, mime_type: Optional[str] = None) -> str:
    """Reads a local file and encodes it as a base64 data URI."""
    if not path.is_file():
        raise FileNotFoundError(f"Image file not found: {path}")
    raw_bytes = path.read_bytes()
    if not mime_type:
        mime_type = mimetypes.guess_type(str(path))[0]
    if not mime_type:
        mime_type = _detect_image_mime(raw_bytes) or "image/jpeg"
    b64_str = base64.b64encode(raw_bytes).decode("utf-8")
    return f"data:{mime_type};base64,{b64_str}"


def encode_image(
    image: Union[str, Path, bytes, Any],
    mime_type: Optional[str] = None,
) -> str:
    """
    Normalizes an image input into a format accepted by the OpenAI Vision API.

    Supports:
    - Web URLs (http:// or https://)
    - Data URIs (data:image/...)
    - Local file paths (str or Path)
    - Raw image bytes
    - PIL.Image objects
    """
    if isinstance(image, str):
        image_str = image.strip()
        if image_str.startswith(("http://", "https://")):
            return image_str
        if image_str.startswith("data:image/"):
            return image_str
        path = Path(image_str)
        if path.exists() and path.is_file():
            return _file_to_data_url(path, mime_type)
        guessed_mime = mime_type or "image/jpeg"
        return f"data:{guessed_mime};base64,{image_str}"

    if isinstance(image, Path):
        return _file_to_data_url(image, mime_type)

    if isinstance(image, (bytes, bytearray)):
        detected_mime = mime_type or _detect_image_mime(image) or "image/jpeg"
        b64_str = base64.b64encode(image).decode("utf-8")
        return f"data:{detected_mime};base64,{b64_str}"

    if hasattr(image, "save") and callable(getattr(image, "save")):
        import io

        buf = io.BytesIO()
        image.save(buf, format="PNG")
        b64_str = base64.b64encode(buf.getvalue()).decode("utf-8")
        return f"data:image/png;base64,{b64_str}"

    raise ValueError(
        f"Unsupported image type: {type(image)}. Expected str (URL/path/base64), Path, bytes, or PIL Image."
    )


def build_vision_content(
    prompt: str,
    images: Union[Union[str, Path, bytes, Any], Sequence[Union[str, Path, bytes, Any]]],
    detail: Literal["auto", "low", "high"] = "auto",
) -> List[Dict[str, Any]]:
    """
    Constructs OpenAI multimodal message content containing text and image_url objects.
    """
    content: List[Dict[str, Any]] = []
    if prompt:
        content.append({"type": "text", "text": prompt})

    img_list = [images] if not isinstance(images, (list, tuple)) else images
    for img in img_list:
        data_url = encode_image(img)
        content.append(
            {
                "type": "image_url",
                "image_url": {
                    "url": data_url,
                    "detail": detail,
                },
            }
        )
    return content


def _parse_docstring_params(doc: str) -> Dict[str, str]:
    """Parses parameter descriptions from Google or Sphinx style docstrings."""
    param_docs: Dict[str, str] = {}
    if not doc:
        return param_docs

    # Sphinx style :param x: desc
    sphinx_matches = re.findall(r":param\s+([a-zA-Z_0-9]+):\s*(.*)", doc)
    for name, desc in sphinx_matches:
        param_docs[name] = desc.strip()

    # Google style Args: / Parameters:
    in_args_block = False
    current_param: Optional[str] = None
    for line in doc.splitlines():
        trimmed = line.strip()
        if re.match(r"^(Args|Arguments|Parameters):\s*$", trimmed):
            in_args_block = True
            continue
        if in_args_block:
            if re.match(r"^[A-Z][a-zA-Z0-9_\s]*:\s*$", trimmed):
                in_args_block = False
                break
            match = re.match(r"^\s*([a-zA-Z_0-9]+)(?:\s*\([^)]*\))?:\s*(.*)", line)
            if match:
                current_param = match.group(1)
                param_docs[current_param] = match.group(2).strip()
            elif current_param and line.startswith("    "):
                param_docs[current_param] += " " + trimmed

    return param_docs


def function_to_tool_schema(func: Callable[..., Any]) -> Dict[str, Any]:
    """
    Automatically converts a Python function into an OpenAI tool definition schema.
    Inspects type annotations, parameter defaults, and docstrings.
    """
    sig = inspect.signature(func)
    doc = inspect.getdoc(func) or ""
    param_docs = _parse_docstring_params(doc)

    type_map: Dict[Any, str] = {
        str: "string",
        int: "integer",
        float: "number",
        bool: "boolean",
        list: "array",
        dict: "object",
        Sequence: "array",
        Iterable: "array",
        List: "array",
        Dict: "object",
        Mapping: "object",
    }

    properties: Dict[str, Any] = {}
    required: List[str] = []

    for param_name, param in sig.parameters.items():
        if param_name in ("self", "cls"):
            continue

        param_type = "string"
        param_annotation = param.annotation

        origin = getattr(param_annotation, "__origin__", None)
        args = getattr(param_annotation, "__args__", ())

        if origin is Union:
            non_none = [a for a in args if a is not type(None)]
            if non_none:
                param_annotation = non_none[0]
                origin = getattr(param_annotation, "__origin__", None)

        if param_annotation in type_map:
            param_type = type_map[param_annotation]
        elif origin in type_map:
            param_type = type_map[origin]

        prop_dict: Dict[str, Any] = {"type": param_type}
        if param_name in param_docs:
            prop_dict["description"] = param_docs[param_name]

        properties[param_name] = prop_dict

        if param.default is inspect.Parameter.empty:
            required.append(param_name)

    func_desc = doc.split("\n\nArgs:")[0].split("\nArgs:")[0].split("\n\nParameters:")[0].strip()
    if not func_desc:
        func_desc = f"Execute function {func.__name__}"

    return {
        "type": "function",
        "function": {
            "name": func.__name__,
            "description": func_desc,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
            },
        },
    }


def format_tool_message(tool_call_id: str, content: Any) -> Dict[str, Any]:
    """Formats the return value of a tool execution into an OpenAI tool message dict."""
    if isinstance(content, (dict, list)):
        serialized = json.dumps(content)
    elif isinstance(content, str):
        serialized = content
    else:
        serialized = str(content)
    return {
        "role": "tool",
        "tool_call_id": tool_call_id,
        "content": serialized,
    }


def execute_tools(
    tool_calls: Sequence[ToolCall],
    tool_registry: Mapping[str, Callable[..., Any]],
) -> List[Dict[str, Any]]:
    """
    Executes tool calls against a registry of callable functions and returns
    a list of tool response messages.
    """
    results: List[Dict[str, Any]] = []
    for tc in tool_calls:
        func = tool_registry.get(tc.name)
        if func is None:
            results.append(
                format_tool_message(tc.id, f"Error: Tool '{tc.name}' not found in registry.")
            )
            continue
        try:
            res = func(**tc.arguments)
            results.append(format_tool_message(tc.id, res))
        except Exception as exc:
            results.append(
                format_tool_message(tc.id, f"Error executing tool '{tc.name}': {type(exc).__name__}: {exc}")
            )
    return results


async def aexecute_tools(
    tool_calls: Sequence[ToolCall],
    tool_registry: Mapping[str, Callable[..., Any]],
) -> List[Dict[str, Any]]:
    """
    Asynchronously executes tool calls against a registry of sync or async callable functions.
    """
    results: List[Dict[str, Any]] = []
    for tc in tool_calls:
        func = tool_registry.get(tc.name)
        if func is None:
            results.append(
                format_tool_message(tc.id, f"Error: Tool '{tc.name}' not found in registry.")
            )
            continue
        try:
            if inspect.iscoroutinefunction(func):
                res = await func(**tc.arguments)
            else:
                res = func(**tc.arguments)
            results.append(format_tool_message(tc.id, res))
        except Exception as exc:
            results.append(
                format_tool_message(tc.id, f"Error executing tool '{tc.name}': {type(exc).__name__}: {exc}")
            )
    return results


# ---------------------------------------------------------------------------
# OpenAIClient
# ---------------------------------------------------------------------------


class OpenAIClient:
    """
    Dedicated OpenAI client with comprehensive feature support:
    - Chat completions (sync and async)
    - Structured JSON (response_format / Pydantic models)
    - Vision (images from URLs, paths, bytes, base64, PIL)
    - Streaming (sync and async generators)
    - Tool / function calling
    - Embeddings (with automatic batching)
    - Resilient exponential backoff retry with jitter
    - Lazy package loading
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        organization: Optional[str] = None,
        project: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: float = 60.0,
        max_retries: int = 3,
        default_model: str = "gpt-4o",
        default_embedding_model: str = "text-embedding-3-small",
        retry_initial_delay: float = 1.0,
        retry_backoff_factor: float = 2.0,
        retry_max_delay: float = 60.0,
        retry_jitter: bool = True,
        **extra_client_kwargs: Any,
    ) -> None:
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.organization = (
            organization
            or os.getenv("OPENAI_ORG_ID")
            or os.getenv("OPENAI_ORGANIZATION")
        )
        self.project = project or os.getenv("OPENAI_PROJECT_ID")
        self.base_url = base_url or os.getenv("OPENAI_BASE_URL")
        self.timeout = timeout
        self.max_retries = max(0, max_retries)
        self.default_model = default_model
        self.default_embedding_model = default_embedding_model

        # Retry configuration
        self.retry_initial_delay = retry_initial_delay
        self.retry_backoff_factor = retry_backoff_factor
        self.retry_max_delay = retry_max_delay
        self.retry_jitter = retry_jitter

        self._extra_client_kwargs = extra_client_kwargs
        self._sync_client: Optional[OpenAI] = None
        self._async_client: Optional[AsyncOpenAI] = None

    @property
    def client(self) -> OpenAI:
        """Lazily initialized synchronous OpenAI client."""
        if self._sync_client is None:
            openai_mod = get_openai()
            self._sync_client = openai_mod.OpenAI(
                api_key=self.api_key,
                organization=self.organization,
                project=self.project,
                base_url=self.base_url,
                timeout=self.timeout,
                max_retries=0,  # Retries are handled by OpenAIClient wrapper
                **self._extra_client_kwargs,
            )
        return self._sync_client

    @property
    def aclient(self) -> AsyncOpenAI:
        """Lazily initialized asynchronous AsyncOpenAI client."""
        if self._async_client is None:
            openai_mod = get_openai()
            self._async_client = openai_mod.AsyncOpenAI(
                api_key=self.api_key,
                organization=self.organization,
                project=self.project,
                base_url=self.base_url,
                timeout=self.timeout,
                max_retries=0,  # Retries are handled by OpenAIClient wrapper
                **self._extra_client_kwargs,
            )
        return self._async_client

    def close(self) -> None:
        """Closes the synchronous client session."""
        if self._sync_client is not None:
            self._sync_client.close()
            self._sync_client = None

    async def aclose(self) -> None:
        """Closes the asynchronous client session."""
        if self._async_client is not None:
            await self._async_client.close()
            self._async_client = None

    def __enter__(self) -> OpenAIClient:
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()

    async def __aenter__(self) -> OpenAIClient:
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        await self.aclose()

    # -----------------------------------------------------------------------
    # Retry Mechanics
    # -----------------------------------------------------------------------

    def _should_retry(self, exc: Exception) -> bool:
        """Determines whether an exception is transient and eligible for retry."""
        openai_mod = _openai_module
        if openai_mod is not None:
            retryable_classes = (
                getattr(openai_mod, "RateLimitError", ()),
                getattr(openai_mod, "APIConnectionError", ()),
                getattr(openai_mod, "APITimeoutError", ()),
                getattr(openai_mod, "InternalServerError", ()),
                getattr(openai_mod, "ConflictError", ()),
            )
            # Filter empty tuples if attributes were not found
            valid_classes = tuple(c for c in retryable_classes if isinstance(c, type))
            if valid_classes and isinstance(exc, valid_classes):
                return True

            api_error_cls = getattr(openai_mod, "APIError", None)
            if api_error_cls and isinstance(exc, api_error_cls):
                status = getattr(exc, "status_code", None)
                if status in (408, 409, 429, 500, 502, 503, 504):
                    return True

        if isinstance(exc, (TimeoutError, ConnectionError, OSError)):
            return True

        return False

    def _extract_retry_after(self, exc: Exception) -> Optional[float]:
        """Extracts Retry-After value in seconds from exception headers if available."""
        response = getattr(exc, "response", None)
        if response is not None and hasattr(response, "headers"):
            retry_header = response.headers.get("retry-after")
            if retry_header is not None:
                try:
                    return float(retry_header)
                except (ValueError, TypeError):
                    pass
        return None

    def _calculate_delay(self, attempt: int, retry_after: Optional[float] = None) -> float:
        """Calculates exponential backoff delay with optional jitter and Retry-After ceiling."""
        delay = self.retry_initial_delay * (self.retry_backoff_factor ** attempt)
        if self.retry_jitter:
            delay = delay * (0.75 + random.random() * 0.5)
        delay = min(delay, self.retry_max_delay)
        if retry_after is not None and retry_after > 0:
            delay = max(delay, retry_after)
        return delay

    def _with_retry(self, func: Callable[[], T]) -> T:
        """Executes a synchronous callable with exponential backoff retry."""
        last_exc: Optional[Exception] = None
        for attempt in range(self.max_retries + 1):
            try:
                return func()
            except Exception as exc:
                last_exc = exc
                if attempt == self.max_retries or not self._should_retry(exc):
                    raise
                retry_after = self._extract_retry_after(exc)
                delay = self._calculate_delay(attempt, retry_after)
                logger.warning(
                    "OpenAI request failed (%s: %s). Retrying in %.2fs (attempt %d/%d)...",
                    type(exc).__name__,
                    exc,
                    delay,
                    attempt + 1,
                    self.max_retries,
                )
                time.sleep(delay)
        if last_exc is not None:
            raise last_exc
        raise RuntimeError("Retry loop exited unexpectedly without result or exception.")

    async def _awith_retry(self, coro_func: Callable[[], Awaitable[T]]) -> T:
        """Executes an asynchronous coroutine callable with exponential backoff retry."""
        last_exc: Optional[Exception] = None
        for attempt in range(self.max_retries + 1):
            try:
                return await coro_func()
            except Exception as exc:
                last_exc = exc
                if attempt == self.max_retries or not self._should_retry(exc):
                    raise
                retry_after = self._extract_retry_after(exc)
                delay = self._calculate_delay(attempt, retry_after)
                logger.warning(
                    "Async OpenAI request failed (%s: %s). Retrying in %.2fs (attempt %d/%d)...",
                    type(exc).__name__,
                    exc,
                    delay,
                    attempt + 1,
                    self.max_retries,
                )
                await asyncio.sleep(delay)
        if last_exc is not None:
            raise last_exc
        raise RuntimeError("Retry loop exited unexpectedly without result or exception.")

    # -----------------------------------------------------------------------
    # Message Normalization & Param Building
    # -----------------------------------------------------------------------

    def _normalize_messages(
        self,
        messages: Union[str, Sequence[Union[Dict[str, Any], Any]]],
        system_prompt: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Normalizes input messages into standard OpenAI message dicts."""
        formatted: List[Dict[str, Any]] = []

        if isinstance(messages, str):
            if system_prompt:
                formatted.append({"role": "system", "content": system_prompt})
            formatted.append({"role": "user", "content": messages})
            return formatted

        raw_list: List[Dict[str, Any]] = []
        for msg in messages:
            if isinstance(msg, dict):
                raw_list.append(dict(msg))
            elif hasattr(msg, "to_dict"):
                raw_list.append(msg.to_dict())
            elif hasattr(msg, "model_dump"):
                raw_list.append(msg.model_dump())
            else:
                raw_list.append({"role": "user", "content": str(msg)})

        if system_prompt:
            if raw_list and raw_list[0].get("role") == "system":
                formatted.append({"role": "system", "content": system_prompt})
                formatted.extend(raw_list[1:])
            else:
                formatted.append({"role": "system", "content": system_prompt})
                formatted.extend(raw_list)
        else:
            formatted = raw_list

        return formatted

    def _prepare_chat_params(
        self,
        messages: Union[str, Sequence[Union[Dict[str, Any], Any]]],
        model: Optional[str] = None,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        max_tokens: Optional[int] = None,
        max_completion_tokens: Optional[int] = None,
        response_format: Optional[Any] = None,
        tools: Optional[Sequence[Union[Dict[str, Any], Callable[..., Any]]]] = None,
        tool_choice: Optional[Union[str, Dict[str, Any]]] = None,
        stop: Optional[Union[str, List[str]]] = None,
        seed: Optional[int] = None,
        presence_penalty: Optional[float] = None,
        frequency_penalty: Optional[float] = None,
        stream: bool = False,
        extra_params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Prepares a validated dictionary of arguments for chat completion creation."""
        model_name = model or self.default_model
        norm_messages = self._normalize_messages(messages, system_prompt=system_prompt)

        params: Dict[str, Any] = {
            "model": model_name,
            "messages": norm_messages,
        }

        if stream:
            params["stream"] = True

        # Handle o-series reasoning models vs standard models
        is_reasoning_model = model_name.startswith(("o1", "o3"))
        if is_reasoning_model:
            token_limit = max_completion_tokens if max_completion_tokens is not None else max_tokens
            if token_limit is not None:
                params["max_completion_tokens"] = token_limit
            if temperature is not None and temperature == 1.0:
                params["temperature"] = temperature
        else:
            if max_completion_tokens is not None:
                params["max_completion_tokens"] = max_completion_tokens
            elif max_tokens is not None:
                params["max_tokens"] = max_tokens
            if temperature is not None:
                params["temperature"] = temperature

        if top_p is not None:
            params["top_p"] = top_p
        if stop is not None:
            params["stop"] = stop
        if seed is not None:
            params["seed"] = seed
        if presence_penalty is not None:
            params["presence_penalty"] = presence_penalty
        if frequency_penalty is not None:
            params["frequency_penalty"] = frequency_penalty
        if response_format is not None:
            params["response_format"] = response_format

        if tools is not None:
            converted_tools: List[Dict[str, Any]] = []
            for t in tools:
                if callable(t) and not isinstance(t, dict):
                    converted_tools.append(function_to_tool_schema(t))
                elif isinstance(t, dict):
                    converted_tools.append(t)
                else:
                    raise TypeError(f"Invalid tool specification of type: {type(t)}")
            params["tools"] = converted_tools
            if tool_choice is not None:
                params["tool_choice"] = tool_choice

        if extra_params:
            params.update(extra_params)

        return params

    def _parse_chat_completion(self, raw_resp: Any) -> ChatResponse:
        """Parses an OpenAI ChatCompletion object into ChatResponse."""
        choice = raw_resp.choices[0] if raw_resp.choices else None
        msg = getattr(choice, "message", None) if choice else None
        content = getattr(msg, "content", "") or ""
        role = getattr(msg, "role", "assistant") or "assistant"
        finish_reason = getattr(choice, "finish_reason", None)

        tool_calls: List[ToolCall] = []
        raw_tool_calls = getattr(msg, "tool_calls", None)
        if raw_tool_calls:
            for rtc in raw_tool_calls:
                tool_calls.append(ToolCall.from_raw(rtc))

        usage = UsageInfo.from_raw(getattr(raw_resp, "usage", None))
        model = getattr(raw_resp, "model", "")
        resp_id = getattr(raw_resp, "id", "")

        return ChatResponse(
            content=content,
            role=role,
            finish_reason=finish_reason,
            tool_calls=tool_calls,
            usage=usage,
            model=model,
            id=resp_id,
            raw=raw_resp,
        )

    # -----------------------------------------------------------------------
    # Synchronous Chat Completions
    # -----------------------------------------------------------------------

    def chat(
        self,
        messages: Union[str, Sequence[Union[Dict[str, Any], Any]]],
        model: Optional[str] = None,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        max_tokens: Optional[int] = None,
        max_completion_tokens: Optional[int] = None,
        response_format: Optional[Any] = None,
        tools: Optional[Sequence[Union[Dict[str, Any], Callable[..., Any]]]] = None,
        tool_choice: Optional[Union[str, Dict[str, Any]]] = None,
        stop: Optional[Union[str, List[str]]] = None,
        seed: Optional[int] = None,
        presence_penalty: Optional[float] = None,
        frequency_penalty: Optional[float] = None,
        **kwargs: Any,
    ) -> ChatResponse:
        """
        Executes a synchronous chat completion with automatic retry.
        """
        params = self._prepare_chat_params(
            messages=messages,
            model=model,
            system_prompt=system_prompt,
            temperature=temperature,
            top_p=top_p,
            max_tokens=max_tokens,
            max_completion_tokens=max_completion_tokens,
            response_format=response_format,
            tools=tools,
            tool_choice=tool_choice,
            stop=stop,
            seed=seed,
            presence_penalty=presence_penalty,
            frequency_penalty=frequency_penalty,
            stream=False,
            extra_params=kwargs,
        )
        raw_resp = self._with_retry(lambda: self.client.chat.completions.create(**params))
        return self._parse_chat_completion(raw_resp)

    complete = chat  # Friendly alias

    # -----------------------------------------------------------------------
    # Asynchronous Chat Completions
    # -----------------------------------------------------------------------

    async def achat(
        self,
        messages: Union[str, Sequence[Union[Dict[str, Any], Any]]],
        model: Optional[str] = None,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        max_tokens: Optional[int] = None,
        max_completion_tokens: Optional[int] = None,
        response_format: Optional[Any] = None,
        tools: Optional[Sequence[Union[Dict[str, Any], Callable[..., Any]]]] = None,
        tool_choice: Optional[Union[str, Dict[str, Any]]] = None,
        stop: Optional[Union[str, List[str]]] = None,
        seed: Optional[int] = None,
        presence_penalty: Optional[float] = None,
        frequency_penalty: Optional[float] = None,
        **kwargs: Any,
    ) -> ChatResponse:
        """
        Executes an asynchronous chat completion with automatic retry.
        """
        params = self._prepare_chat_params(
            messages=messages,
            model=model,
            system_prompt=system_prompt,
            temperature=temperature,
            top_p=top_p,
            max_tokens=max_tokens,
            max_completion_tokens=max_completion_tokens,
            response_format=response_format,
            tools=tools,
            tool_choice=tool_choice,
            stop=stop,
            seed=seed,
            presence_penalty=presence_penalty,
            frequency_penalty=frequency_penalty,
            stream=False,
            extra_params=kwargs,
        )
        raw_resp = await self._awith_retry(lambda: self.aclient.chat.completions.create(**params))
        return self._parse_chat_completion(raw_resp)

    acomplete = achat  # Friendly alias

    # -----------------------------------------------------------------------
    # Structured JSON & Schema Parsing
    # -----------------------------------------------------------------------

    def chat_structured(
        self,
        messages: Union[str, Sequence[Union[Dict[str, Any], Any]]],
        response_format: Union[Dict[str, Any], Type[Any]],
        model: Optional[str] = None,
        system_prompt: Optional[str] = None,
        **kwargs: Any,
    ) -> ChatResponse:
        """
        Requests a structured JSON response and parses the output.

        Supports:
        - Pydantic BaseModel classes (via beta.chat.completions.parse or schema validation)
        - OpenAI JSON schemas ({"type": "json_schema", ...})
        - JSON object mode ({"type": "json_object"})
        """
        is_pydantic = isinstance(response_format, type) and (
            hasattr(response_format, "model_validate_json") or hasattr(response_format, "parse_raw")
        )

        if is_pydantic:
            # First attempt: OpenAI SDK Beta Parse feature
            if hasattr(self.client.beta.chat.completions, "parse"):
                params = self._prepare_chat_params(
                    messages=messages,
                    model=model,
                    system_prompt=system_prompt,
                    response_format=response_format,
                    extra_params=kwargs,
                )
                try:
                    raw_resp = self._with_retry(
                        lambda: self.client.beta.chat.completions.parse(**params)
                    )
                    resp = self._parse_chat_completion(raw_resp)
                    if raw_resp.choices and hasattr(raw_resp.choices[0].message, "parsed"):
                        resp.parsed = raw_resp.choices[0].message.parsed
                    return resp
                except Exception as exc:
                    logger.debug("beta.chat.completions.parse fallback triggered: %s", exc)

            # Fallback for models or endpoints not supporting beta parse
            schema = (
                response_format.model_json_schema()
                if hasattr(response_format, "model_json_schema")
                else response_format.schema()  # type: ignore[attr-defined]
            )
            json_schema_fmt = {
                "type": "json_schema",
                "json_schema": {
                    "name": response_format.__name__,
                    "schema": schema,
                    "strict": True,
                },
            }
            try:
                resp = self.chat(
                    messages=messages,
                    model=model,
                    system_prompt=system_prompt,
                    response_format=json_schema_fmt,
                    **kwargs,
                )
            except Exception:
                resp = self.chat(
                    messages=messages,
                    model=model,
                    system_prompt=system_prompt,
                    response_format={"type": "json_object"},
                    **kwargs,
                )

            if hasattr(response_format, "model_validate_json"):
                resp.parsed = response_format.model_validate_json(resp.content)
            elif hasattr(response_format, "parse_raw"):
                resp.parsed = response_format.parse_raw(resp.content)  # type: ignore[attr-defined]
            return resp

        # Dict response_format
        resp = self.chat(
            messages=messages,
            model=model,
            system_prompt=system_prompt,
            response_format=response_format,
            **kwargs,
        )
        try:
            resp.parsed = extract_json(resp.content)
        except Exception as exc:
            logger.debug("JSON parsing of response content failed: %s", exc)
        return resp

    complete_json = chat_structured  # Friendly alias

    async def achat_structured(
        self,
        messages: Union[str, Sequence[Union[Dict[str, Any], Any]]],
        response_format: Union[Dict[str, Any], Type[Any]],
        model: Optional[str] = None,
        system_prompt: Optional[str] = None,
        **kwargs: Any,
    ) -> ChatResponse:
        """
        Asynchronously requests a structured JSON response and parses the output.
        """
        is_pydantic = isinstance(response_format, type) and (
            hasattr(response_format, "model_validate_json") or hasattr(response_format, "parse_raw")
        )

        if is_pydantic:
            if hasattr(self.aclient.beta.chat.completions, "parse"):
                params = self._prepare_chat_params(
                    messages=messages,
                    model=model,
                    system_prompt=system_prompt,
                    response_format=response_format,
                    extra_params=kwargs,
                )
                try:
                    raw_resp = await self._awith_retry(
                        lambda: self.aclient.beta.chat.completions.parse(**params)
                    )
                    resp = self._parse_chat_completion(raw_resp)
                    if raw_resp.choices and hasattr(raw_resp.choices[0].message, "parsed"):
                        resp.parsed = raw_resp.choices[0].message.parsed
                    return resp
                except Exception as exc:
                    logger.debug("Async beta.chat.completions.parse fallback triggered: %s", exc)

            schema = (
                response_format.model_json_schema()
                if hasattr(response_format, "model_json_schema")
                else response_format.schema()  # type: ignore[attr-defined]
            )
            json_schema_fmt = {
                "type": "json_schema",
                "json_schema": {
                    "name": response_format.__name__,
                    "schema": schema,
                    "strict": True,
                },
            }
            try:
                resp = await self.achat(
                    messages=messages,
                    model=model,
                    system_prompt=system_prompt,
                    response_format=json_schema_fmt,
                    **kwargs,
                )
            except Exception:
                resp = await self.achat(
                    messages=messages,
                    model=model,
                    system_prompt=system_prompt,
                    response_format={"type": "json_object"},
                    **kwargs,
                )

            if hasattr(response_format, "model_validate_json"):
                resp.parsed = response_format.model_validate_json(resp.content)
            elif hasattr(response_format, "parse_raw"):
                resp.parsed = response_format.parse_raw(resp.content)  # type: ignore[attr-defined]
            return resp

        resp = await self.achat(
            messages=messages,
            model=model,
            system_prompt=system_prompt,
            response_format=response_format,
            **kwargs,
        )
        try:
            resp.parsed = extract_json(resp.content)
        except Exception as exc:
            logger.debug("JSON parsing of async response content failed: %s", exc)
        return resp

    acomplete_json = achat_structured  # Friendly alias

    # -----------------------------------------------------------------------
    # Vision
    # -----------------------------------------------------------------------

    def chat_with_vision(
        self,
        prompt: str,
        images: Union[Union[str, Path, bytes, Any], Sequence[Union[str, Path, bytes, Any]]],
        detail: Literal["auto", "low", "high"] = "auto",
        model: Optional[str] = None,
        system_prompt: Optional[str] = None,
        **kwargs: Any,
    ) -> ChatResponse:
        """
        Executes a multimodal vision request with one or more images.
        """
        content = build_vision_content(prompt=prompt, images=images, detail=detail)
        messages = [{"role": "user", "content": content}]
        return self.chat(
            messages=messages,
            model=model,
            system_prompt=system_prompt,
            **kwargs,
        )

    async def achat_with_vision(
        self,
        prompt: str,
        images: Union[Union[str, Path, bytes, Any], Sequence[Union[str, Path, bytes, Any]]],
        detail: Literal["auto", "low", "high"] = "auto",
        model: Optional[str] = None,
        system_prompt: Optional[str] = None,
        **kwargs: Any,
    ) -> ChatResponse:
        """
        Asynchronously executes a multimodal vision request with one or more images.
        """
        content = build_vision_content(prompt=prompt, images=images, detail=detail)
        messages = [{"role": "user", "content": content}]
        return await self.achat(
            messages=messages,
            model=model,
            system_prompt=system_prompt,
            **kwargs,
        )

    # -----------------------------------------------------------------------
    # Streaming
    # -----------------------------------------------------------------------

    def stream_chat(
        self,
        messages: Union[str, Sequence[Union[Dict[str, Any], Any]]],
        model: Optional[str] = None,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        max_tokens: Optional[int] = None,
        max_completion_tokens: Optional[int] = None,
        yield_chunks: bool = False,
        **kwargs: Any,
    ) -> Generator[Union[str, Any], None, None]:
        """
        Streams chat completions synchronously.

        Args:
            yield_chunks: If True, yields raw ChatCompletionChunk objects.
                          If False (default), yields string delta tokens.
        """
        params = self._prepare_chat_params(
            messages=messages,
            model=model,
            system_prompt=system_prompt,
            temperature=temperature,
            top_p=top_p,
            max_tokens=max_tokens,
            max_completion_tokens=max_completion_tokens,
            stream=True,
            extra_params=kwargs,
        )
        stream = self._with_retry(lambda: self.client.chat.completions.create(**params))
        for chunk in stream:
            if yield_chunks:
                yield chunk
            else:
                if chunk.choices and chunk.choices[0].delta:
                    delta_text = chunk.choices[0].delta.content
                    if delta_text:
                        yield delta_text

    chat_stream = stream_chat  # Friendly alias

    async def astream_chat(
        self,
        messages: Union[str, Sequence[Union[Dict[str, Any], Any]]],
        model: Optional[str] = None,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        max_tokens: Optional[int] = None,
        max_completion_tokens: Optional[int] = None,
        yield_chunks: bool = False,
        **kwargs: Any,
    ) -> AsyncGenerator[Union[str, Any], None]:
        """
        Streams chat completions asynchronously.

        Args:
            yield_chunks: If True, yields raw ChatCompletionChunk objects.
                          If False (default), yields string delta tokens.
        """
        params = self._prepare_chat_params(
            messages=messages,
            model=model,
            system_prompt=system_prompt,
            temperature=temperature,
            top_p=top_p,
            max_tokens=max_tokens,
            max_completion_tokens=max_completion_tokens,
            stream=True,
            extra_params=kwargs,
        )
        stream = await self._awith_retry(lambda: self.aclient.chat.completions.create(**params))
        async for chunk in stream:
            if yield_chunks:
                yield chunk
            else:
                if chunk.choices and chunk.choices[0].delta:
                    delta_text = chunk.choices[0].delta.content
                    if delta_text:
                        yield delta_text

    achat_stream = astream_chat  # Friendly alias

    # -----------------------------------------------------------------------
    # Embeddings
    # -----------------------------------------------------------------------

    def create_embeddings(
        self,
        input: Union[str, Sequence[str]],
        model: Optional[str] = None,
        dimensions: Optional[int] = None,
        batch_size: int = 128,
        **kwargs: Any,
    ) -> EmbeddingResponse:
        """
        Generates embeddings for one or more text strings, automatically handling
        chunked batching for large inputs.
        """
        model_name = model or self.default_embedding_model
        texts = [input] if isinstance(input, str) else list(input)

        if not texts:
            return EmbeddingResponse(embeddings=[], model=model_name)

        all_vectors: List[List[float]] = []
        total_prompt_tokens = 0
        total_tokens = 0
        last_raw: Any = None

        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            params: Dict[str, Any] = {
                "model": model_name,
                "input": batch,
            }
            if dimensions is not None:
                params["dimensions"] = dimensions
            params.update(kwargs)

            raw_resp = self._with_retry(lambda: self.client.embeddings.create(**params))
            last_raw = raw_resp
            sorted_data = sorted(raw_resp.data, key=lambda d: getattr(d, "index", 0))
            all_vectors.extend([d.embedding for d in sorted_data])

            if getattr(raw_resp, "usage", None):
                total_prompt_tokens += getattr(raw_resp.usage, "prompt_tokens", 0) or 0
                total_tokens += getattr(raw_resp.usage, "total_tokens", 0) or 0

        usage = (
            UsageInfo(
                prompt_tokens=total_prompt_tokens,
                completion_tokens=0,
                total_tokens=total_tokens,
            )
            if total_tokens > 0
            else None
        )

        return EmbeddingResponse(
            embeddings=all_vectors,
            model=getattr(last_raw, "model", model_name) if last_raw else model_name,
            usage=usage,
            raw=last_raw,
        )

    def embed(
        self,
        input: Union[str, Sequence[str]],
        model: Optional[str] = None,
        dimensions: Optional[int] = None,
        batch_size: int = 128,
        **kwargs: Any,
    ) -> Union[List[float], List[List[float]]]:
        """
        Convenience method returning raw embedding vector(s).
        Returns List[float] for a single string input, or List[List[float]] for a sequence.
        """
        res = self.create_embeddings(
            input=input,
            model=model,
            dimensions=dimensions,
            batch_size=batch_size,
            **kwargs,
        )
        if isinstance(input, str):
            return res.first
        return res.embeddings

    async def acreate_embeddings(
        self,
        input: Union[str, Sequence[str]],
        model: Optional[str] = None,
        dimensions: Optional[int] = None,
        batch_size: int = 128,
        **kwargs: Any,
    ) -> EmbeddingResponse:
        """
        Asynchronously generates embeddings with chunked batching.
        """
        model_name = model or self.default_embedding_model
        texts = [input] if isinstance(input, str) else list(input)

        if not texts:
            return EmbeddingResponse(embeddings=[], model=model_name)

        all_vectors: List[List[float]] = []
        total_prompt_tokens = 0
        total_tokens = 0
        last_raw: Any = None

        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            params: Dict[str, Any] = {
                "model": model_name,
                "input": batch,
            }
            if dimensions is not None:
                params["dimensions"] = dimensions
            params.update(kwargs)

            raw_resp = await self._awith_retry(lambda: self.aclient.embeddings.create(**params))
            last_raw = raw_resp
            sorted_data = sorted(raw_resp.data, key=lambda d: getattr(d, "index", 0))
            all_vectors.extend([d.embedding for d in sorted_data])

            if getattr(raw_resp, "usage", None):
                total_prompt_tokens += getattr(raw_resp.usage, "prompt_tokens", 0) or 0
                total_tokens += getattr(raw_resp.usage, "total_tokens", 0) or 0

        usage = (
            UsageInfo(
                prompt_tokens=total_prompt_tokens,
                completion_tokens=0,
                total_tokens=total_tokens,
            )
            if total_tokens > 0
            else None
        )

        return EmbeddingResponse(
            embeddings=all_vectors,
            model=getattr(last_raw, "model", model_name) if last_raw else model_name,
            usage=usage,
            raw=last_raw,
        )

    async def aembed(
        self,
        input: Union[str, Sequence[str]],
        model: Optional[str] = None,
        dimensions: Optional[int] = None,
        batch_size: int = 128,
        **kwargs: Any,
    ) -> Union[List[float], List[List[float]]]:
        """
        Asynchronous convenience method returning raw embedding vector(s).
        """
        res = await self.acreate_embeddings(
            input=input,
            model=model,
            dimensions=dimensions,
            batch_size=batch_size,
            **kwargs,
        )
        if isinstance(input, str):
            return res.first
        return res.embeddings


__all__ = [
    "OpenAIClient",
    "ChatResponse",
    "ToolCall",
    "UsageInfo",
    "EmbeddingResponse",
    "get_openai",
    "extract_json",
    "encode_image",
    "build_vision_content",
    "function_to_tool_schema",
    "format_tool_message",
    "execute_tools",
    "aexecute_tools",
]
