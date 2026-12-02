"""Dedicated Anthropic / Claude LLM Client.

Features:
- Messages API: Full support for /v1/messages endpoint with Claude 3, 3.5, and 3.7 models.
- Vision: Multimodal image input support (file paths, bytes, base64, URLs, PIL images).
- Streaming: Sync and async token streaming as well as raw streaming events.
- Async: First-class asyncio support with AsyncAnthropicClient and async methods.
- System Prompts: Supports top-level system prompts, structured system blocks, and
  auto-extraction of system messages from chat history.
- Tool Use: Complete function calling support, schema auto-generation from Python functions,
  and multi-turn tool execution loop.
- Retry: Built-in exponential backoff retry for rate limits (429), overloaded errors (529),
  server errors (5xx), and network timeouts.
- Lazy Import: The `anthropic` SDK is imported lazily on demand, allowing the module
  to be loaded safely even when the package is not installed.
"""

from __future__ import annotations

import asyncio
import base64
import functools
import inspect
import json
import logging
import mimetypes
import os
import random
import sys
import time
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import (
    TYPE_CHECKING,
    Any,
    AsyncGenerator,
    AsyncIterable,
    AsyncIterator,
    Awaitable,
    Callable,
    Dict,
    Generator,
    Iterable,
    Iterator,
    List,
    Literal,
    Mapping,
    Optional,
    Sequence,
    Set,
    Tuple,
    TypeVar,
    Union,
    cast,
)

if TYPE_CHECKING:
    import anthropic
    from anthropic import Anthropic, AsyncAnthropic
    from anthropic.types import Message, MessageStreamEvent, TextBlock, ToolUseBlock

# Module-level logger
logger = logging.getLogger("ai_platform.llm.anthropic_client")

# ---------------------------------------------------------------------------
# Constants & Model Catalog
# ---------------------------------------------------------------------------

DEFAULT_MODEL = "claude-3-5-sonnet-20241022"
DEFAULT_MAX_TOKENS = 4096
DEFAULT_TEMPERATURE = 1.0
DEFAULT_TIMEOUT = 60.0

MODEL_ALIASES: Dict[str, str] = {
    # Claude 3.7
    "claude-3-7-sonnet": "claude-3-7-sonnet-20250219",
    "claude-3.7-sonnet": "claude-3-7-sonnet-20250219",
    "sonnet-3.7": "claude-3-7-sonnet-20250219",
    "sonnet-3-7": "claude-3-7-sonnet-20250219",
    # Claude 3.5 Sonnet
    "claude-3-5-sonnet": "claude-3-5-sonnet-20241022",
    "claude-3.5-sonnet": "claude-3-5-sonnet-20241022",
    "claude-3-5-sonnet-latest": "claude-3-5-sonnet-20241022",
    "sonnet-3.5": "claude-3-5-sonnet-20241022",
    "sonnet-3-5": "claude-3-5-sonnet-20241022",
    "sonnet": "claude-3-5-sonnet-20241022",
    # Claude 3.5 Haiku
    "claude-3-5-haiku": "claude-3-5-haiku-20241022",
    "claude-3.5-haiku": "claude-3-5-haiku-20241022",
    "claude-3-5-haiku-latest": "claude-3-5-haiku-20241022",
    "haiku-3.5": "claude-3-5-haiku-20241022",
    "haiku-3-5": "claude-3-5-haiku-20241022",
    "haiku": "claude-3-5-haiku-20241022",
    # Claude 3 Opus
    "claude-3-opus": "claude-3-opus-20240229",
    "claude-3.0-opus": "claude-3-opus-20240229",
    "claude-3-opus-latest": "claude-3-opus-20240229",
    "opus": "claude-3-opus-20240229",
    # Claude 3 Legacy
    "claude-3-sonnet": "claude-3-sonnet-20240229",
    "claude-3-haiku": "claude-3-haiku-20240307",
}

SUPPORTED_IMAGE_TYPES: Set[str] = {
    "image/jpeg",
    "image/png",
    "image/gif",
    "image/webp",
}

RETRYABLE_STATUS_CODES: Tuple[int, ...] = (429, 500, 502, 503, 504, 529)

T = TypeVar("T")


# ---------------------------------------------------------------------------
# Lazy Import Helper
# ---------------------------------------------------------------------------

_ANTHROPIC_MODULE: Optional[Any] = None


def get_anthropic_module() -> Any:
    """Lazily import and return the official `anthropic` SDK module.

    Raises:
        AnthropicDependencyError: If the `anthropic` package is not installed.
    """
    global _ANTHROPIC_MODULE
    if _ANTHROPIC_MODULE is not None:
        return _ANTHROPIC_MODULE

    try:
        import anthropic  # type: ignore

        _ANTHROPIC_MODULE = anthropic
        return _ANTHROPIC_MODULE
    except ImportError as exc:
        raise AnthropicDependencyError(
            "The 'anthropic' package is required to use the AnthropicClient. "
            "Install it with: pip install anthropic"
        ) from exc


# ---------------------------------------------------------------------------
# Custom Exceptions
# ---------------------------------------------------------------------------


class AnthropicClientError(Exception):
    """Base exception for all Anthropic client operations."""


class AnthropicDependencyError(AnthropicClientError, ImportError):
    """Raised when the 'anthropic' package is missing at runtime."""


class AnthropicConfigError(AnthropicClientError):
    """Raised when configuration or credentials (e.g. API key) are invalid."""


class AnthropicAPIError(AnthropicClientError):
    """Raised when the Anthropic API returns an error response."""

    def __init__(
        self,
        message: str,
        status_code: Optional[int] = None,
        error_type: Optional[str] = None,
        raw_error: Optional[Any] = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.error_type = error_type
        self.raw_error = raw_error


class AnthropicRateLimitError(AnthropicAPIError):
    """Raised when Anthropic returns a 429 Rate Limit error."""


class AnthropicOverloadedError(AnthropicAPIError):
    """Raised when Anthropic returns a 529 Overloaded error."""


class AnthropicAuthError(AnthropicAPIError):
    """Raised when authentication fails (401/403)."""


# ---------------------------------------------------------------------------
# Data Models
# ---------------------------------------------------------------------------


@dataclass
class ToolCall:
    """Represents a tool call invoked by Claude."""

    id: str
    name: str
    arguments: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "arguments": self.arguments,
        }


@dataclass
class Usage:
    """Token usage metrics reported by Anthropic."""

    input_tokens: int = 0
    output_tokens: int = 0
    cache_creation_input_tokens: int = 0
    cache_read_input_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens

    def to_dict(self) -> Dict[str, int]:
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "cache_creation_input_tokens": self.cache_creation_input_tokens,
            "cache_read_input_tokens": self.cache_read_input_tokens,
            "total_tokens": self.total_tokens,
        }


@dataclass
class AnthropicResponse:
    """Unified response object returned by AnthropicClient."""

    id: str
    model: str
    role: str = "assistant"
    content: List[Dict[str, Any]] = field(default_factory=list)
    text: str = ""
    tool_calls: List[ToolCall] = field(default_factory=list)
    stop_reason: Optional[str] = None
    stop_sequence: Optional[str] = None
    usage: Usage = field(default_factory=Usage)
    raw: Any = None

    def __str__(self) -> str:
        return self.text

    @property
    def has_tool_calls(self) -> bool:
        """True if the response contains one or more tool calls."""
        return len(self.tool_calls) > 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert response to a serializable dictionary."""
        return {
            "id": self.id,
            "model": self.model,
            "role": self.role,
            "content": self.content,
            "text": self.text,
            "tool_calls": [tc.to_dict() for tc in self.tool_calls],
            "stop_reason": self.stop_reason,
            "stop_sequence": self.stop_sequence,
            "usage": self.usage.to_dict(),
        }


# ---------------------------------------------------------------------------
# Helper Utilities: Models, Images, Tools, and Messages
# ---------------------------------------------------------------------------


def resolve_model(model_name: Optional[str]) -> str:
    """Resolve aliases to official Anthropic model identifier."""
    if not model_name:
        return os.environ.get("ANTHROPIC_MODEL", DEFAULT_MODEL)
    normalized = model_name.strip().lower()
    return MODEL_ALIASES.get(normalized, model_name)


def detect_image_mime(data: bytes) -> str:
    """Detect image MIME type from binary headers (magic numbers)."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"GIF87a") or data.startswith(b"GIF89a"):
        return "image/gif"
    if len(data) >= 12 and data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    return "image/jpeg"


def encode_image(
    image: Union[str, Path, bytes, Any],
    media_type: Optional[str] = None,
) -> Tuple[str, str]:
    """Convert an image input to a base64 string and MIME type.

    Accepts:
    - Path or filepath string
    - Bytes buffer
    - Base64 string (plain or data URL)
    - HTTP/HTTPS URL (fetches binary)
    - PIL Image instance (if PIL is installed)

    Returns:
        Tuple of (base64_encoded_str, media_type)
    """
    # 1. PIL Image support
    if hasattr(image, "save") and hasattr(image, "format"):
        import io

        buf = io.BytesIO()
        fmt = getattr(image, "format", None) or "PNG"
        image.save(buf, format=fmt)
        raw_bytes = buf.getvalue()
        mime = media_type or f"image/{fmt.lower()}"
        if mime == "image/jpg":
            mime = "image/jpeg"
        return base64.b64encode(raw_bytes).decode("utf-8"), mime

    # 2. Raw bytes
    if isinstance(image, (bytes, bytearray)):
        raw_bytes = bytes(image)
        mime = media_type or detect_image_mime(raw_bytes)
        return base64.b64encode(raw_bytes).decode("utf-8"), mime

    # 3. Path or string
    if isinstance(image, (str, Path)):
        # Check if Path or local file
        path = Path(image) if isinstance(image, Path) else None
        if path is None and isinstance(image, str) and not image.startswith(("data:", "http://", "https://")):
            if os.path.exists(image):
                path = Path(image)

        if path and path.is_file():
            raw_bytes = path.read_bytes()
            guessed_mime, _ = mimetypes.guess_type(str(path))
            mime = media_type or guessed_mime or detect_image_mime(raw_bytes)
            return base64.b64encode(raw_bytes).decode("utf-8"), mime

        # String handling
        img_str = str(image).strip()

        # Data URL: data:image/png;base64,...
        if img_str.startswith("data:"):
            header, _, data = img_str.partition(",")
            mime_part = header.replace("data:", "").split(";")[0]
            mime = media_type or mime_part or "image/jpeg"
            return data.strip(), mime

        # Remote URL
        if img_str.startswith(("http://", "https://")):
            req = urllib.request.Request(
                img_str,
                headers={"User-Agent": "ShortVideoStudio-AnthropicClient/1.0"},
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                raw_bytes = resp.read()
                content_type = resp.headers.get_content_type()
                mime = media_type or content_type or detect_image_mime(raw_bytes)
                return base64.b64encode(raw_bytes).decode("utf-8"), mime

        # Assume raw base64 string
        # Clean potential newlines or spaces
        clean_b64 = "".join(img_str.split())
        try:
            sample = base64.b64decode(clean_b64[:128] + "==")
            mime = media_type or detect_image_mime(sample)
            return clean_b64, mime
        except Exception:
            # Fallback
            return clean_b64, media_type or "image/jpeg"

    raise ValueError(f"Unsupported image input type: {type(image)}")


def create_image_block(
    image: Union[str, Path, bytes, Any],
    media_type: Optional[str] = None,
    cache_control: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Build an Anthropic vision image block.

    Args:
        image: Filepath, bytes, URL, or base64 string.
        media_type: Optional image MIME type.
        cache_control: Optional Anthropic prompt caching directive, e.g.
            {"type": "ephemeral"}.
    """
    b64_data, mime = encode_image(image, media_type=media_type)
    if mime not in SUPPORTED_IMAGE_TYPES:
        logger.warning(
            f"Image MIME type '{mime}' might not be officially supported by Anthropic. "
            f"Supported types: {SUPPORTED_IMAGE_TYPES}"
        )

    block: Dict[str, Any] = {
        "type": "image",
        "source": {
            "type": "base64",
            "media_type": mime,
            "data": b64_data,
        },
    }
    if cache_control:
        block["cache_control"] = cache_control
    return block


def callable_to_tool_schema(func: Callable[..., Any]) -> Dict[str, Any]:
    """Auto-generate an Anthropic tool schema from a Python callable's signature and docstrings."""
    name = getattr(func, "__name__", "custom_tool")
    full_doc = inspect.getdoc(func) or ""

    # Split docstring into summary description and parameter descriptions
    doc_lines = full_doc.strip().splitlines()
    desc_lines = []
    param_docs: Dict[str, str] = {}

    current_section = None
    for line in doc_lines:
        s_line = line.strip()
        if s_line.lower().startswith(("args:", "parameters:", "arguments:")):
            current_section = "args"
            continue
        elif s_line.lower().startswith(("returns:", "yields:", "raises:", "example:")):
            current_section = None
            continue

        if current_section == "args" and ":" in s_line:
            p_name, _, p_desc = s_line.partition(":")
            p_name = p_name.strip().split()[0].rstrip("()")
            param_docs[p_name] = p_desc.strip()
        elif s_line.startswith(":param "):
            parts = s_line[7:].split(":", 1)
            p_name = parts[0].strip()
            p_desc = parts[1].strip() if len(parts) > 1 else ""
            param_docs[p_name] = p_desc
        elif current_section is None and not param_docs:
            desc_lines.append(s_line)

    description = " ".join(desc_lines).strip() or f"Execute {name}"

    sig = inspect.signature(func)
    type_map = {
        str: "string",
        int: "integer",
        float: "number",
        bool: "boolean",
        list: "array",
        dict: "object",
    }

    properties: Dict[str, Any] = {}
    required: List[str] = []

    for param_name, param in sig.parameters.items():
        if param_name in ("self", "cls"):
            continue

        schema_type = "string"
        ann = param.annotation

        if ann != inspect.Parameter.empty:
            if ann in type_map:
                schema_type = type_map[ann]
            elif hasattr(ann, "__origin__"):
                origin = ann.__origin__
                if origin in (list, Sequence, Iterable):
                    schema_type = "array"
                elif origin in (dict, Mapping):
                    schema_type = "object"
                elif origin is Union:
                    args = [a for a in ann.__args__ if a is not type(None)]
                    if args and args[0] in type_map:
                        schema_type = type_map[args[0]]

        prop: Dict[str, Any] = {"type": schema_type}
        if param_name in param_docs:
            prop["description"] = param_docs[param_name]

        properties[param_name] = prop

        if param.default == inspect.Parameter.empty:
            required.append(param_name)

    return {
        "name": name,
        "description": description,
        "input_schema": {
            "type": "object",
            "properties": properties,
            "required": required,
        },
    }


def format_tool_definition(
    tool: Union[Dict[str, Any], Callable[..., Any]],
) -> Tuple[Dict[str, Any], Optional[Callable[..., Any]]]:
    """Normalize a tool into (AnthropicToolSchemaDict, optional_callable)."""
    if callable(tool):
        schema = callable_to_tool_schema(tool)
        return schema, tool
    elif isinstance(tool, dict):
        if "name" in tool and ("input_schema" in tool or "parameters" in tool):
            schema = dict(tool)
            # Normalize OpenAI 'parameters' to Anthropic 'input_schema'
            if "parameters" in schema and "input_schema" not in schema:
                schema["input_schema"] = schema.pop("parameters")
            return schema, None
        raise ValueError(f"Invalid tool dictionary structure: {tool}")
    raise ValueError(f"Expected callable or dict for tool, got: {type(tool)}")


def format_tool_result(
    tool_use_id: str,
    content: Any,
    is_error: bool = False,
) -> Dict[str, Any]:
    """Build an Anthropic tool_result content block."""
    if isinstance(content, (dict, list)):
        str_content = json.dumps(content, ensure_ascii=False)
    else:
        str_content = str(content)

    result_block: Dict[str, Any] = {
        "type": "tool_result",
        "tool_use_id": tool_use_id,
        "content": str_content,
    }
    if is_error:
        result_block["is_error"] = True
    return result_block


def _content_block_to_dict(block: Any) -> Dict[str, Any]:
    """Convert an SDK content block (Pydantic / dataclass / dict / mock) into a plain dict."""
    if isinstance(block, dict):
        return dict(block)

    # Check for direct attributes first (safe against mocks and Pydantic objects)
    b_type = getattr(block, "type", None)
    if isinstance(b_type, str):
        if b_type == "text":
            return {"type": "text", "text": str(getattr(block, "text", ""))}
        elif b_type == "tool_use":
            raw_input = getattr(block, "input", {})
            return {
                "type": "tool_use",
                "id": str(getattr(block, "id", "")),
                "name": str(getattr(block, "name", "")),
                "input": dict(raw_input) if isinstance(raw_input, dict) else raw_input,
            }
        elif b_type == "tool_result":
            return {
                "type": "tool_result",
                "tool_use_id": str(getattr(block, "tool_use_id", "")),
                "content": getattr(block, "content", ""),
                "is_error": bool(getattr(block, "is_error", False)),
            }

    # Fall back to Pydantic v2 / v1 dump methods
    model_dump_fn = getattr(block, "model_dump", None)
    if callable(model_dump_fn):
        try:
            dumped = model_dump_fn()
            if isinstance(dumped, dict):
                return dumped
        except Exception:
            pass

    dict_fn = getattr(block, "dict", None)
    if callable(dict_fn):
        try:
            dumped = dict_fn()
            if isinstance(dumped, dict):
                return dumped
        except Exception:
            pass

    return {"type": str(getattr(block, "type", "text")), "text": str(block)}


def normalize_messages(
    messages: Union[str, Sequence[Union[Dict[str, Any], Any]]],
    system: Optional[Union[str, List[Dict[str, Any]]]] = None,
) -> Tuple[List[Dict[str, Any]], Optional[Union[str, List[Dict[str, Any]]]]]:
    """Normalize chat messages for Anthropic Messages API.

    Performs:
    1. Wraps raw string prompt into a user message.
    2. Extracts any messages with `role == 'system'` and combines them with
       the top-level `system` prompt parameter.
    3. Merges consecutive messages with identical roles to satisfy Anthropic's
       alternating role constraint.
    4. Ensures first message is user role.
    """
    if isinstance(messages, str):
        return [{"role": "user", "content": messages}], system

    extracted_system_parts: List[str] = []
    cleaned_messages: List[Dict[str, Any]] = []

    for msg in messages:
        if isinstance(msg, dict):
            role = msg.get("role", "user")
            content = msg.get("content", "")
        else:
            role = getattr(msg, "role", "user")
            content = getattr(msg, "content", "")

        if role == "system":
            if isinstance(content, str):
                extracted_system_parts.append(content)
            elif isinstance(content, list):
                for part in content:
                    if isinstance(part, dict) and "text" in part:
                        extracted_system_parts.append(part["text"])
                    elif hasattr(part, "text"):
                        extracted_system_parts.append(getattr(part, "text"))
                    else:
                        extracted_system_parts.append(str(part))
            continue

        # Convert block lists if needed
        if isinstance(content, list):
            norm_blocks = [_content_block_to_dict(b) for b in content]
            cleaned_messages.append({"role": role, "content": norm_blocks})
        else:
            cleaned_messages.append({"role": role, "content": content})

    # Combine extracted system texts with explicit system
    merged_system = system
    if extracted_system_parts:
        extracted_combined = "\n\n".join(extracted_system_parts)
        if merged_system is None:
            merged_system = extracted_combined
        elif isinstance(merged_system, str):
            merged_system = f"{merged_system}\n\n{extracted_combined}"
        elif isinstance(merged_system, list):
            merged_system = list(merged_system) + [{"type": "text", "text": extracted_combined}]

    # Ensure strictly alternating roles and valid sequence
    if not cleaned_messages:
        cleaned_messages = [{"role": "user", "content": ""}]

    # Prepend dummy user message if history starts with assistant
    if cleaned_messages[0]["role"] == "assistant":
        cleaned_messages.insert(0, {"role": "user", "content": "..."})

    coalesced: List[Dict[str, Any]] = []
    for msg in cleaned_messages:
        if not coalesced:
            coalesced.append(msg)
            continue

        prev = coalesced[-1]
        if prev["role"] == msg["role"]:
            # Merge contents
            p_content = prev["content"]
            m_content = msg["content"]

            p_list = p_content if isinstance(p_content, list) else [{"type": "text", "text": str(p_content)}]
            m_list = m_content if isinstance(m_content, list) else [{"type": "text", "text": str(m_content)}]

            prev["content"] = p_list + m_list
        else:
            coalesced.append(msg)

    return coalesced, merged_system


# ---------------------------------------------------------------------------
# Retry Logic with Exponential Backoff and Jitter
# ---------------------------------------------------------------------------


def is_retryable_exception(exc: Exception, status_codes: Sequence[int] = RETRYABLE_STATUS_CODES) -> bool:
    """Determine whether an exception is transient and should be retried."""
    # 1. HTTP status code check
    code = getattr(exc, "status_code", None)
    if code is not None and code in status_codes:
        return True

    # 2. Known SDK exception class names
    name = exc.__class__.__name__
    retryable_names = {
        "RateLimitError",
        "OverloadedError",
        "InternalServerError",
        "APIConnectionError",
        "APITimeoutError",
        "ServiceUnavailableError",
        "GatewayTimeoutError",
    }
    if name in retryable_names:
        return True

    # 3. Connection and timeout errors
    if isinstance(exc, (ConnectionError, TimeoutError, asyncio.TimeoutError)):
        return True

    # 4. Message inspection for transient error markers
    msg = str(exc).lower()
    markers = ("rate limit", "overloaded", "connection reset", "529", "timeout", "timed out", "service unavailable")
    if any(m in msg for m in markers):
        return True

    return False


def calculate_backoff_delay(
    attempt: int,
    initial_delay: float,
    max_delay: float,
    backoff_factor: float,
    jitter: bool,
) -> float:
    """Compute backoff delay with optional random jitter."""
    delay = min(max_delay, initial_delay * (backoff_factor ** (attempt - 1)))
    if jitter:
        delay = delay * (0.75 + random.random() * 0.5)  # 75% to 125%
    return max(0.0, delay)


def execute_with_retry(
    func: Callable[[], T],
    max_retries: int = 3,
    initial_delay: float = 1.0,
    max_delay: float = 30.0,
    backoff_factor: float = 2.0,
    jitter: bool = True,
    status_codes: Sequence[int] = RETRYABLE_STATUS_CODES,
    log: Optional[logging.Logger] = None,
) -> T:
    """Execute a synchronous function with exponential backoff retries."""
    active_logger = log or logger
    attempts = max(0, max_retries)

    for attempt in range(1, attempts + 2):
        try:
            return func()
        except Exception as exc:
            if attempt > attempts or not is_retryable_exception(exc, status_codes):
                raise
            delay = calculate_backoff_delay(attempt, initial_delay, max_delay, backoff_factor, jitter)
            active_logger.warning(
                f"Anthropic call failed with {exc.__class__.__name__}: {exc}. "
                f"Retrying in {delay:.2f}s (attempt {attempt}/{attempts})..."
            )
            time.sleep(delay)

    raise RuntimeError("Retry loop exited unexpectedly")


async def aexecute_with_retry(
    afunc: Callable[[], Awaitable[T]],
    max_retries: int = 3,
    initial_delay: float = 1.0,
    max_delay: float = 30.0,
    backoff_factor: float = 2.0,
    jitter: bool = True,
    status_codes: Sequence[int] = RETRYABLE_STATUS_CODES,
    log: Optional[logging.Logger] = None,
) -> T:
    """Execute an asynchronous coroutine with exponential backoff retries."""
    active_logger = log or logger
    attempts = max(0, max_retries)

    for attempt in range(1, attempts + 2):
        try:
            return await afunc()
        except Exception as exc:
            if attempt > attempts or not is_retryable_exception(exc, status_codes):
                raise
            delay = calculate_backoff_delay(attempt, initial_delay, max_delay, backoff_factor, jitter)
            active_logger.warning(
                f"Async Anthropic call failed with {exc.__class__.__name__}: {exc}. "
                f"Retrying in {delay:.2f}s (attempt {attempt}/{attempts})..."
            )
            await asyncio.sleep(delay)

    raise RuntimeError("Async retry loop exited unexpectedly")


# ---------------------------------------------------------------------------
# Dedicated Anthropic Client
# ---------------------------------------------------------------------------


class AnthropicClient:
    """High-performance, feature-rich Anthropic / Claude client.

    Supports:
    - Messages API (/v1/messages)
    - Multimodal Vision (files, bytes, base64, URLs, PIL)
    - Synchronous and Asynchronous token streaming
    - System Prompts & Cache Control
    - Tools / Function Calling with schema auto-inference
    - Built-in Exponential Backoff Retry
    - Lazy loading of the `anthropic` SDK
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        default_model: str = DEFAULT_MODEL,
        default_max_tokens: int = DEFAULT_MAX_TOKENS,
        default_temperature: float = DEFAULT_TEMPERATURE,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = 3,
        retry_initial_delay: float = 1.0,
        retry_max_delay: float = 30.0,
        retry_backoff_factor: float = 2.0,
        enable_retry: bool = True,
        headers: Optional[Dict[str, str]] = None,
        **client_kwargs: Any,
    ) -> None:
        """Initialize the AnthropicClient.

        Args:
            api_key: Anthropic API key. Defaults to ANTHROPIC_API_KEY or CLAUDE_API_KEY env vars.
            base_url: Optional custom base URL (e.g. proxy or local gateway).
            default_model: Default model to use when not specified.
            default_max_tokens: Default max tokens to sample.
            default_temperature: Default sampling temperature.
            timeout: Network request timeout in seconds.
            max_retries: Number of retry attempts on transient errors.
            retry_initial_delay: Initial retry delay in seconds.
            retry_max_delay: Cap on exponential retry delay.
            retry_backoff_factor: Multiplier for exponential backoff.
            enable_retry: Whether to automatically retry on transient errors.
            headers: Optional custom HTTP headers to pass to Anthropic.
            **client_kwargs: Additional arguments forwarded to anthropic.Anthropic().
        """
        self.api_key = (
            api_key
            or os.environ.get("ANTHROPIC_API_KEY")
            or os.environ.get("CLAUDE_API_KEY")
        )
        self.base_url = base_url
        self.default_model = resolve_model(default_model)
        self.default_max_tokens = default_max_tokens
        self.default_temperature = default_temperature
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_initial_delay = retry_initial_delay
        self.retry_max_delay = retry_max_delay
        self.retry_backoff_factor = retry_backoff_factor
        self.enable_retry = enable_retry
        self.headers = headers
        self.client_kwargs = client_kwargs

        self._client: Optional[Any] = None
        self._async_client: Optional[Any] = None

    # -----------------------------------------------------------------------
    # Lazy SDK Client Accessors
    # -----------------------------------------------------------------------

    @property
    def client(self) -> Any:
        """Get or lazily initialize the synchronous Anthropic SDK client."""
        if self._client is None:
            sdk = get_anthropic_module()
            kwargs: Dict[str, Any] = {
                "timeout": self.timeout,
                "max_retries": 0,  # We manage retries ourselves
                **self.client_kwargs,
            }
            if self.api_key:
                kwargs["api_key"] = self.api_key
            if self.base_url:
                kwargs["base_url"] = self.base_url
            if self.headers:
                kwargs["default_headers"] = self.headers

            try:
                self._client = sdk.Anthropic(**kwargs)
            except Exception as err:
                raise AnthropicConfigError(f"Failed to instantiate Anthropic client: {err}") from err
        return self._client

    @property
    def async_client(self) -> Any:
        """Get or lazily initialize the asynchronous Anthropic SDK client."""
        if self._async_client is None:
            sdk = get_anthropic_module()
            kwargs: Dict[str, Any] = {
                "timeout": self.timeout,
                "max_retries": 0,  # We manage retries ourselves
                **self.client_kwargs,
            }
            if self.api_key:
                kwargs["api_key"] = self.api_key
            if self.base_url:
                kwargs["base_url"] = self.base_url
            if self.headers:
                kwargs["default_headers"] = self.headers

            try:
                self._async_client = sdk.AsyncAnthropic(**kwargs)
            except Exception as err:
                raise AnthropicConfigError(f"Failed to instantiate AsyncAnthropic client: {err}") from err
        return self._async_client

    @property
    def is_available(self) -> bool:
        """Check if the anthropic package is installed and API key is present."""
        try:
            get_anthropic_module()
            return bool(self.api_key or os.environ.get("ANTHROPIC_API_KEY"))
        except AnthropicDependencyError:
            return False

    # -----------------------------------------------------------------------
    # Response Parsing Internal Helper
    # -----------------------------------------------------------------------

    def _parse_sdk_message(self, raw_msg: Any) -> AnthropicResponse:
        """Transform an Anthropic SDK Message object into our AnthropicResponse."""
        msg_id = getattr(raw_msg, "id", "")
        model = getattr(raw_msg, "model", self.default_model)
        role = getattr(raw_msg, "role", "assistant")
        stop_reason = getattr(raw_msg, "stop_reason", None)
        stop_sequence = getattr(raw_msg, "stop_sequence", None)

        # Parse Usage
        raw_usage = getattr(raw_msg, "usage", None)
        usage = Usage(
            input_tokens=getattr(raw_usage, "input_tokens", 0) if raw_usage else 0,
            output_tokens=getattr(raw_usage, "output_tokens", 0) if raw_usage else 0,
            cache_creation_input_tokens=getattr(raw_usage, "cache_creation_input_tokens", 0) if raw_usage else 0,
            cache_read_input_tokens=getattr(raw_usage, "cache_read_input_tokens", 0) if raw_usage else 0,
        )

        # Parse content blocks
        raw_blocks = getattr(raw_msg, "content", []) or []
        parsed_blocks: List[Dict[str, Any]] = []
        text_parts: List[str] = []
        tool_calls: List[ToolCall] = []

        for b in raw_blocks:
            b_dict = _content_block_to_dict(b)
            parsed_blocks.append(b_dict)

            b_type = b_dict.get("type")
            if b_type == "text":
                text_parts.append(b_dict.get("text", ""))
            elif b_type == "tool_use":
                tool_calls.append(
                    ToolCall(
                        id=b_dict.get("id", ""),
                        name=b_dict.get("name", ""),
                        arguments=b_dict.get("input", {}) or {},
                    )
                )

        combined_text = "".join(text_parts)

        return AnthropicResponse(
            id=msg_id,
            model=model,
            role=role,
            content=parsed_blocks,
            text=combined_text,
            tool_calls=tool_calls,
            stop_reason=stop_reason,
            stop_sequence=stop_sequence,
            usage=usage,
            raw=raw_msg,
        )

    # -----------------------------------------------------------------------
    # Core Synchronous API: create_message
    # -----------------------------------------------------------------------

    def create_message(
        self,
        messages: Union[str, Sequence[Union[Dict[str, Any], Any]]],
        *,
        system: Optional[Union[str, List[Dict[str, Any]]]] = None,
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        top_k: Optional[int] = None,
        stop_sequences: Optional[List[str]] = None,
        tools: Optional[Sequence[Union[Dict[str, Any], Callable[..., Any]]]] = None,
        tool_choice: Optional[Union[str, Dict[str, Any]]] = None,
        stream: bool = False,
        extra_headers: Optional[Dict[str, str]] = None,
        **kwargs: Any,
    ) -> AnthropicResponse:
        """Create a message via Anthropic Messages API (/v1/messages).

        Args:
            messages: Prompt string or list of message objects/dicts.
            system: Optional system prompt or structured system blocks.
            model: Model identifier or alias.
            max_tokens: Max output tokens.
            temperature: Sampling temperature (0.0 to 1.0).
            top_p: Nucleus sampling factor.
            top_k: Top-k sampling limit.
            stop_sequences: Custom sequences to stop generation.
            tools: Optional sequence of tool schemas or Python callables.
            tool_choice: "auto", "any", {"type": "tool", "name": "..."}, etc.
            stream: Whether to stream (use .stream() for convenience).
            extra_headers: Optional request-specific headers.
            **kwargs: Extra parameters passed to the underlying client.

        Returns:
            AnthropicResponse
        """
        norm_messages, norm_system = normalize_messages(messages, system=system)
        target_model = resolve_model(model or self.default_model)
        target_max_tokens = max_tokens or self.default_max_tokens
        target_temp = self.default_temperature if temperature is None else temperature

        params: Dict[str, Any] = {
            "model": target_model,
            "max_tokens": target_max_tokens,
            "messages": norm_messages,
            **kwargs,
        }

        if norm_system:
            params["system"] = norm_system
        if target_temp is not None:
            params["temperature"] = target_temp
        if top_p is not None:
            params["top_p"] = top_p
        if top_k is not None:
            params["top_k"] = top_k
        if stop_sequences:
            params["stop_sequences"] = stop_sequences
        if extra_headers:
            params["extra_headers"] = extra_headers

        if tools:
            formatted_tools: List[Dict[str, Any]] = []
            for t in tools:
                schema, _ = format_tool_definition(t)
                formatted_tools.append(schema)
            params["tools"] = formatted_tools

            if tool_choice:
                if isinstance(tool_choice, str):
                    if tool_choice in ("auto", "any"):
                        params["tool_choice"] = {"type": tool_choice}
                    else:
                        params["tool_choice"] = {"type": "tool", "name": tool_choice}
                elif isinstance(tool_choice, dict):
                    params["tool_choice"] = tool_choice

        def _call() -> Any:
            return self.client.messages.create(**params)

        if self.enable_retry:
            raw_msg = execute_with_retry(
                _call,
                max_retries=self.max_retries,
                initial_delay=self.retry_initial_delay,
                max_delay=self.retry_max_delay,
                backoff_factor=self.retry_backoff_factor,
            )
        else:
            raw_msg = _call()

        return self._parse_sdk_message(raw_msg)

    # -----------------------------------------------------------------------
    # Core Asynchronous API: acreate_message
    # -----------------------------------------------------------------------

    async def acreate_message(
        self,
        messages: Union[str, Sequence[Union[Dict[str, Any], Any]]],
        *,
        system: Optional[Union[str, List[Dict[str, Any]]]] = None,
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        top_k: Optional[int] = None,
        stop_sequences: Optional[List[str]] = None,
        tools: Optional[Sequence[Union[Dict[str, Any], Callable[..., Any]]]] = None,
        tool_choice: Optional[Union[str, Dict[str, Any]]] = None,
        stream: bool = False,
        extra_headers: Optional[Dict[str, str]] = None,
        **kwargs: Any,
    ) -> AnthropicResponse:
        """Asynchronously create a message via Anthropic Messages API."""
        norm_messages, norm_system = normalize_messages(messages, system=system)
        target_model = resolve_model(model or self.default_model)
        target_max_tokens = max_tokens or self.default_max_tokens
        target_temp = self.default_temperature if temperature is None else temperature

        params: Dict[str, Any] = {
            "model": target_model,
            "max_tokens": target_max_tokens,
            "messages": norm_messages,
            **kwargs,
        }

        if norm_system:
            params["system"] = norm_system
        if target_temp is not None:
            params["temperature"] = target_temp
        if top_p is not None:
            params["top_p"] = top_p
        if top_k is not None:
            params["top_k"] = top_k
        if stop_sequences:
            params["stop_sequences"] = stop_sequences
        if extra_headers:
            params["extra_headers"] = extra_headers

        if tools:
            formatted_tools: List[Dict[str, Any]] = []
            for t in tools:
                schema, _ = format_tool_definition(t)
                formatted_tools.append(schema)
            params["tools"] = formatted_tools

            if tool_choice:
                if isinstance(tool_choice, str):
                    if tool_choice in ("auto", "any"):
                        params["tool_choice"] = {"type": tool_choice}
                    else:
                        params["tool_choice"] = {"type": "tool", "name": tool_choice}
                elif isinstance(tool_choice, dict):
                    params["tool_choice"] = tool_choice

        async def _acall() -> Any:
            return await self.async_client.messages.create(**params)

        if self.enable_retry:
            raw_msg = await aexecute_with_retry(
                _acall,
                max_retries=self.max_retries,
                initial_delay=self.retry_initial_delay,
                max_delay=self.retry_max_delay,
                backoff_factor=self.retry_backoff_factor,
            )
        else:
            raw_msg = await _acall()

        return self._parse_sdk_message(raw_msg)

    # -----------------------------------------------------------------------
    # Convenience Text Generation
    # -----------------------------------------------------------------------

    def generate(
        self,
        prompt: str,
        *,
        system: Optional[str] = None,
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        **kwargs: Any,
    ) -> str:
        """Generate text from a prompt string (returns text string directly)."""
        response = self.create_message(
            messages=prompt,
            system=system,
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            **kwargs,
        )
        return response.text

    async def agenerate(
        self,
        prompt: str,
        *,
        system: Optional[str] = None,
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        **kwargs: Any,
    ) -> str:
        """Asynchronously generate text from a prompt string."""
        response = await self.acreate_message(
            messages=prompt,
            system=system,
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            **kwargs,
        )
        return response.text

    # -----------------------------------------------------------------------
    # Streaming Support: Sync & Async
    # -----------------------------------------------------------------------

    def stream(
        self,
        messages: Union[str, Sequence[Union[Dict[str, Any], Any]]],
        *,
        system: Optional[Union[str, List[Dict[str, Any]]]] = None,
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        stop_sequences: Optional[List[str]] = None,
        tools: Optional[Sequence[Union[Dict[str, Any], Callable[..., Any]]]] = None,
        **kwargs: Any,
    ) -> Generator[str, None, None]:
        """Stream text deltas synchronously.

        Yields:
            str: Each newly generated text token/chunk.
        """
        norm_messages, norm_system = normalize_messages(messages, system=system)
        target_model = resolve_model(model or self.default_model)
        target_max_tokens = max_tokens or self.default_max_tokens
        target_temp = self.default_temperature if temperature is None else temperature

        params: Dict[str, Any] = {
            "model": target_model,
            "max_tokens": target_max_tokens,
            "messages": norm_messages,
            **kwargs,
        }
        if norm_system:
            params["system"] = norm_system
        if target_temp is not None:
            params["temperature"] = target_temp
        if stop_sequences:
            params["stop_sequences"] = stop_sequences
        if tools:
            params["tools"] = [format_tool_definition(t)[0] for t in tools]

        with self.client.messages.stream(**params) as stream_ctx:
            for text_delta in stream_ctx.text_stream:
                yield text_delta

    async def astream(
        self,
        messages: Union[str, Sequence[Union[Dict[str, Any], Any]]],
        *,
        system: Optional[Union[str, List[Dict[str, Any]]]] = None,
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        stop_sequences: Optional[List[str]] = None,
        tools: Optional[Sequence[Union[Dict[str, Any], Callable[..., Any]]]] = None,
        **kwargs: Any,
    ) -> AsyncGenerator[str, None]:
        """Stream text deltas asynchronously.

        Yields:
            str: Each newly generated text token/chunk.
        """
        norm_messages, norm_system = normalize_messages(messages, system=system)
        target_model = resolve_model(model or self.default_model)
        target_max_tokens = max_tokens or self.default_max_tokens
        target_temp = self.default_temperature if temperature is None else temperature

        params: Dict[str, Any] = {
            "model": target_model,
            "max_tokens": target_max_tokens,
            "messages": norm_messages,
            **kwargs,
        }
        if norm_system:
            params["system"] = norm_system
        if target_temp is not None:
            params["temperature"] = target_temp
        if stop_sequences:
            params["stop_sequences"] = stop_sequences
        if tools:
            params["tools"] = [format_tool_definition(t)[0] for t in tools]

        async with self.async_client.messages.stream(**params) as stream_ctx:
            async for text_delta in stream_ctx.text_stream:
                yield text_delta

    def stream_events(
        self,
        messages: Union[str, Sequence[Union[Dict[str, Any], Any]]],
        *,
        system: Optional[Union[str, List[Dict[str, Any]]]] = None,
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        **kwargs: Any,
    ) -> Generator[Any, None, None]:
        """Stream raw MessageStreamEvent objects synchronously."""
        norm_messages, norm_system = normalize_messages(messages, system=system)
        params: Dict[str, Any] = {
            "model": resolve_model(model or self.default_model),
            "max_tokens": max_tokens or self.default_max_tokens,
            "messages": norm_messages,
            "stream": True,
            **kwargs,
        }
        if norm_system:
            params["system"] = norm_system
        if temperature is not None:
            params["temperature"] = temperature

        event_stream = self.client.messages.create(**params)
        for event in event_stream:
            yield event

    async def astream_events(
        self,
        messages: Union[str, Sequence[Union[Dict[str, Any], Any]]],
        *,
        system: Optional[Union[str, List[Dict[str, Any]]]] = None,
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        **kwargs: Any,
    ) -> AsyncGenerator[Any, None]:
        """Stream raw MessageStreamEvent objects asynchronously."""
        norm_messages, norm_system = normalize_messages(messages, system=system)
        params: Dict[str, Any] = {
            "model": resolve_model(model or self.default_model),
            "max_tokens": max_tokens or self.default_max_tokens,
            "messages": norm_messages,
            "stream": True,
            **kwargs,
        }
        if norm_system:
            params["system"] = norm_system
        if temperature is not None:
            params["temperature"] = temperature

        event_stream = await self.async_client.messages.create(**params)
        async for event in event_stream:
            yield event

    # -----------------------------------------------------------------------
    # Vision Support
    # -----------------------------------------------------------------------

    def analyze_image(
        self,
        image: Union[str, Path, bytes, Any],
        prompt: str = "Describe this image in detail.",
        *,
        system: Optional[str] = None,
        model: Optional[str] = None,
        media_type: Optional[str] = None,
        max_tokens: Optional[int] = None,
        **kwargs: Any,
    ) -> str:
        """Analyze a single image with a prompt using Claude Vision."""
        img_block = create_image_block(image, media_type=media_type)
        content = [img_block, {"type": "text", "text": prompt}]
        messages = [{"role": "user", "content": content}]

        resp = self.create_message(
            messages=messages,
            system=system,
            model=model,
            max_tokens=max_tokens,
            **kwargs,
        )
        return resp.text

    async def aanalyze_image(
        self,
        image: Union[str, Path, bytes, Any],
        prompt: str = "Describe this image in detail.",
        *,
        system: Optional[str] = None,
        model: Optional[str] = None,
        media_type: Optional[str] = None,
        max_tokens: Optional[int] = None,
        **kwargs: Any,
    ) -> str:
        """Asynchronously analyze a single image with Claude Vision."""
        img_block = create_image_block(image, media_type=media_type)
        content = [img_block, {"type": "text", "text": prompt}]
        messages = [{"role": "user", "content": content}]

        resp = await self.acreate_message(
            messages=messages,
            system=system,
            model=model,
            max_tokens=max_tokens,
            **kwargs,
        )
        return resp.text

    def analyze_images(
        self,
        images: Sequence[Union[str, Path, bytes, Any]],
        prompt: str = "Analyze these images and explain the differences and key details.",
        *,
        system: Optional[str] = None,
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        **kwargs: Any,
    ) -> str:
        """Analyze multiple images with Claude Vision."""
        content: List[Dict[str, Any]] = []
        for img in images:
            content.append(create_image_block(img))
        content.append({"type": "text", "text": prompt})

        messages = [{"role": "user", "content": content}]
        resp = self.create_message(
            messages=messages,
            system=system,
            model=model,
            max_tokens=max_tokens,
            **kwargs,
        )
        return resp.text

    async def aanalyze_images(
        self,
        images: Sequence[Union[str, Path, bytes, Any]],
        prompt: str = "Analyze these images and explain the differences and key details.",
        *,
        system: Optional[str] = None,
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        **kwargs: Any,
    ) -> str:
        """Asynchronously analyze multiple images with Claude Vision."""
        content: List[Dict[str, Any]] = []
        for img in images:
            content.append(create_image_block(img))
        content.append({"type": "text", "text": prompt})

        messages = [{"role": "user", "content": content}]
        resp = await self.acreate_message(
            messages=messages,
            system=system,
            model=model,
            max_tokens=max_tokens,
            **kwargs,
        )
        return resp.text

    # -----------------------------------------------------------------------
    # Tool Use & Multi-turn Execution Loop
    # -----------------------------------------------------------------------

    def chat_with_tools(
        self,
        messages: Union[str, Sequence[Union[Dict[str, Any], Any]]],
        tools: Sequence[Union[Dict[str, Any], Callable[..., Any]]],
        *,
        max_steps: int = 5,
        system: Optional[Union[str, List[Dict[str, Any]]]] = None,
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        **kwargs: Any,
    ) -> Tuple[AnthropicResponse, List[Dict[str, Any]]]:
        """Execute a multi-turn chat with automatic tool invocation.

        Takes a message list and tools (schemas or python callables). If Claude
        invokes tool calls, executes registered functions, passes tool_result
        blocks back to Claude, and continues until Claude produces a final answer
        or reaches max_steps.

        Returns:
            Tuple of (final_response, conversation_history)
        """
        schemas: List[Dict[str, Any]] = []
        tool_map: Dict[str, Callable[..., Any]] = {}

        for t in tools:
            schema, fn = format_tool_definition(t)
            schemas.append(schema)
            if fn:
                tool_map[schema["name"]] = fn

        norm_msgs, norm_system = normalize_messages(messages, system=system)
        history: List[Dict[str, Any]] = list(norm_msgs)

        current_response: Optional[AnthropicResponse] = None

        for step in range(max_steps):
            response = self.create_message(
                messages=history,
                tools=schemas,
                system=norm_system,
                model=model,
                max_tokens=max_tokens,
                temperature=temperature,
                **kwargs,
            )
            current_response = response

            # Record assistant turn in history with raw content blocks
            history.append({"role": "assistant", "content": response.content})

            # Check if tools were called
            if not response.has_tool_calls or response.stop_reason != "tool_use":
                return response, history

            # Execute tool calls
            tool_results: List[Dict[str, Any]] = []
            for tc in response.tool_calls:
                fn = tool_map.get(tc.name)
                if fn:
                    try:
                        if inspect.iscoroutinefunction(fn):
                            # Run async func synchronously
                            res = asyncio.run(fn(**tc.arguments))
                        else:
                            res = fn(**tc.arguments)
                        tool_results.append(format_tool_result(tc.id, res, is_error=False))
                    except Exception as err:
                        logger.exception(f"Error executing tool '{tc.name}'")
                        tool_results.append(
                            format_tool_result(
                                tc.id,
                                f"Error executing tool '{tc.name}': {err}",
                                is_error=True,
                            )
                        )
                else:
                    tool_results.append(
                        format_tool_result(
                            tc.id,
                            f"Tool '{tc.name}' not found or no callable registered.",
                            is_error=True,
                        )
                    )

            # Record user tool result turn
            history.append({"role": "user", "content": tool_results})

        # Reached max steps
        logger.warning(f"chat_with_tools reached max_steps ({max_steps})")
        assert current_response is not None
        return current_response, history

    async def achat_with_tools(
        self,
        messages: Union[str, Sequence[Union[Dict[str, Any], Any]]],
        tools: Sequence[Union[Dict[str, Any], Callable[..., Any]]],
        *,
        max_steps: int = 5,
        system: Optional[Union[str, List[Dict[str, Any]]]] = None,
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        **kwargs: Any,
    ) -> Tuple[AnthropicResponse, List[Dict[str, Any]]]:
        """Asynchronously execute a multi-turn chat with automatic tool invocation."""
        schemas: List[Dict[str, Any]] = []
        tool_map: Dict[str, Callable[..., Any]] = {}

        for t in tools:
            schema, fn = format_tool_definition(t)
            schemas.append(schema)
            if fn:
                tool_map[schema["name"]] = fn

        norm_msgs, norm_system = normalize_messages(messages, system=system)
        history: List[Dict[str, Any]] = list(norm_msgs)

        current_response: Optional[AnthropicResponse] = None

        for step in range(max_steps):
            response = await self.acreate_message(
                messages=history,
                tools=schemas,
                system=norm_system,
                model=model,
                max_tokens=max_tokens,
                temperature=temperature,
                **kwargs,
            )
            current_response = response

            history.append({"role": "assistant", "content": response.content})

            if not response.has_tool_calls or response.stop_reason != "tool_use":
                return response, history

            tool_results: List[Dict[str, Any]] = []
            for tc in response.tool_calls:
                fn = tool_map.get(tc.name)
                if fn:
                    try:
                        if inspect.iscoroutinefunction(fn):
                            res = await fn(**tc.arguments)
                        else:
                            res = await asyncio.to_thread(fn, **tc.arguments)
                        tool_results.append(format_tool_result(tc.id, res, is_error=False))
                    except Exception as err:
                        logger.exception(f"Async tool '{tc.name}' execution failed")
                        tool_results.append(
                            format_tool_result(
                                tc.id,
                                f"Error executing tool '{tc.name}': {err}",
                                is_error=True,
                            )
                        )
                else:
                    tool_results.append(
                        format_tool_result(
                            tc.id,
                            f"Tool '{tc.name}' not found or no callable registered.",
                            is_error=True,
                        )
                    )

            history.append({"role": "user", "content": tool_results})

        assert current_response is not None
        return current_response, history

    # -----------------------------------------------------------------------
    # Token Counting Support (Beta / Estimation)
    # -----------------------------------------------------------------------

    def count_tokens(
        self,
        messages: Union[str, Sequence[Union[Dict[str, Any], Any]]],
        *,
        system: Optional[Union[str, List[Dict[str, Any]]]] = None,
        model: Optional[str] = None,
        **kwargs: Any,
    ) -> int:
        """Count tokens for messages using Anthropic's token counting API or approximation."""
        norm_messages, norm_system = normalize_messages(messages, system=system)
        target_model = resolve_model(model or self.default_model)

        # Try official SDK count_tokens if supported
        try:
            if hasattr(self.client.messages, "count_tokens"):
                call_args: Dict[str, Any] = {
                    "model": target_model,
                    "messages": norm_messages,
                    **kwargs,
                }
                if norm_system:
                    call_args["system"] = norm_system
                result = self.client.messages.count_tokens(**call_args)
                return getattr(result, "input_tokens", 0)
        except Exception as err:
            logger.debug(f"Official count_tokens unavailable ({err}); falling back to estimation.")

        # Approximation: ~4 chars per token for English text
        total_chars = 0
        if norm_system:
            total_chars += len(str(norm_system))
        for m in norm_messages:
            total_chars += len(str(m.get("content", "")))
        return max(1, total_chars // 4)

    # -----------------------------------------------------------------------
    # Resource Lifecycle & Context Management
    # -----------------------------------------------------------------------

    def close(self) -> None:
        """Close sync client connection pool."""
        if self._client is not None:
            if hasattr(self._client, "close"):
                self._client.close()
            self._client = None

    async def aclose(self) -> None:
        """Close async client connection pool."""
        if self._async_client is not None:
            if hasattr(self._async_client, "close"):
                await self._async_client.close()
            self._async_client = None

    def __enter__(self) -> AnthropicClient:
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()

    async def __aenter__(self) -> AnthropicClient:
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        await self.aclose()


# ---------------------------------------------------------------------------
# Dedicated AsyncAnthropicClient
# ---------------------------------------------------------------------------


class AsyncAnthropicClient:
    """Dedicated Asynchronous Claude Client.

    Provides a clean, async-native interface delegating to AnthropicClient.
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self._underlying = AnthropicClient(*args, **kwargs)

    @property
    def client(self) -> Any:
        return self._underlying.async_client

    @property
    def is_available(self) -> bool:
        return self._underlying.is_available

    async def create_message(self, *args: Any, **kwargs: Any) -> AnthropicResponse:
        return await self._underlying.acreate_message(*args, **kwargs)

    async def generate(self, *args: Any, **kwargs: Any) -> str:
        return await self._underlying.agenerate(*args, **kwargs)

    def stream(self, *args: Any, **kwargs: Any) -> AsyncGenerator[str, None]:
        return self._underlying.astream(*args, **kwargs)

    def stream_events(self, *args: Any, **kwargs: Any) -> AsyncGenerator[Any, None]:
        return self._underlying.astream_events(*args, **kwargs)

    async def chat_with_tools(self, *args: Any, **kwargs: Any) -> Tuple[AnthropicResponse, List[Dict[str, Any]]]:
        return await self._underlying.achat_with_tools(*args, **kwargs)

    async def analyze_image(self, *args: Any, **kwargs: Any) -> str:
        return await self._underlying.aanalyze_image(*args, **kwargs)

    async def analyze_images(self, *args: Any, **kwargs: Any) -> str:
        return await self._underlying.aanalyze_images(*args, **kwargs)

    async def count_tokens(self, *args: Any, **kwargs: Any) -> int:
        return await asyncio.to_thread(self._underlying.count_tokens, *args, **kwargs)

    async def close(self) -> None:
        await self._underlying.aclose()

    async def __aenter__(self) -> AsyncAnthropicClient:
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        await self.close()


# ---------------------------------------------------------------------------
# Module Exports
# ---------------------------------------------------------------------------

__all__ = [
    # Clients
    "AnthropicClient",
    "AsyncAnthropicClient",
    # Models & Dataclasses
    "AnthropicResponse",
    "ToolCall",
    "Usage",
    # Helper Functions
    "callable_to_tool_schema",
    "create_image_block",
    "detect_image_mime",
    "encode_image",
    "format_tool_definition",
    "format_tool_result",
    "get_anthropic_module",
    "is_retryable_exception",
    "normalize_messages",
    "resolve_model",
    # Constants
    "DEFAULT_MODEL",
    "DEFAULT_MAX_TOKENS",
    "DEFAULT_TEMPERATURE",
    "MODEL_ALIASES",
    "SUPPORTED_IMAGE_TYPES",
    "RETRYABLE_STATUS_CODES",
    # Exceptions
    "AnthropicClientError",
    "AnthropicDependencyError",
    "AnthropicConfigError",
    "AnthropicAPIError",
    "AnthropicRateLimitError",
    "AnthropicOverloadedError",
    "AnthropicAuthError",
]
