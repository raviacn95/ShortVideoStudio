"""Dedicated Google Gemini client using the official google-genai SDK.

Features:
- Text generation (synchronous & asynchronous)
- Structured JSON output with Pydantic model or JSON schema validation (response_schema)
- Multimodal Vision support (file paths, raw bytes, PIL images, base64 data URIs, Cloud URIs)
- Streaming support (sync & async text token generators, raw chunk iterators)
- Fully asynchronous API counterparts for all operations
- System instructions (configurable at client level and per request)
- Configurable safety settings with presets (OFF/BLOCK_NONE, DEFAULT, STRICT, PERMISSIVE)
- Model selection with sensible defaults and environment-aware overrides
- Accurate token counting (sync & async)
- Exponential backoff retry with full random jitter for transient errors (429, 503, connection timeouts)
"""

from __future__ import annotations

import asyncio
import base64
import inspect
import io
import json
import logging
import mimetypes
import os
import random
import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import (
    Any,
    AsyncIterator,
    Awaitable,
    Callable,
    Dict,
    Iterator,
    List,
    Optional,
    Type,
    TypeVar,
    Union,
)

from google import genai
from google.genai import types
from google.genai import errors

try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

try:
    from pydantic import BaseModel
    PYDANTIC_AVAILABLE = True
except ImportError:
    BaseModel = Any  # type: ignore
    PYDANTIC_AVAILABLE = False

try:
    from ai_platform.common.config.settings import get_settings
except ImportError:
    get_settings = None

logger = logging.getLogger(__name__)

T = TypeVar("T")


class GeminiModel(str, Enum):
    """Popular Google Gemini models."""
    FLASH = "gemini-2.5-flash"
    FLASH_2_5 = "gemini-2.5-flash"
    FLASH_2_0 = "gemini-2.0-flash"
    FLASH_LITE = "gemini-2.0-flash-lite"
    PRO = "gemini-2.5-pro"
    PRO_2_5 = "gemini-2.5-pro"
    FLASH_1_5 = "gemini-1.5-flash"
    PRO_1_5 = "gemini-1.5-pro"
    FLASH_3_8 = "gemini-3.8-flash"
    DEFAULT = "gemini-2.5-flash"


class SafetyPreset(str, Enum):
    """Pre-configured safety filter presets."""
    OFF = "off"
    BLOCK_NONE = "block_none"
    DEFAULT = "default"
    PERMISSIVE = "permissive"
    STRICT = "strict"


@dataclass
class GeminiResponse:
    """Standardized response envelope for Gemini content generation."""
    text: str
    parsed: Optional[Any] = None
    raw: Optional[types.GenerateContentResponse] = None
    prompt_tokens: int = 0
    candidate_tokens: int = 0
    total_tokens: int = 0
    cached_content_tokens: int = 0
    finish_reason: Optional[str] = None
    model_version: Optional[str] = None

    def __str__(self) -> str:
        return self.text

    @classmethod
    def from_genai_response(
        cls,
        response: types.GenerateContentResponse,
        parsed_override: Optional[Any] = None,
    ) -> "GeminiResponse":
        """Construct GeminiResponse from raw google.genai GenerateContentResponse."""
        text = response.text or ""
        parsed = parsed_override if parsed_override is not None else getattr(response, "parsed", None)

        prompt_tokens = 0
        candidate_tokens = 0
        total_tokens = 0
        cached_tokens = 0
        if response.usage_metadata:
            prompt_tokens = response.usage_metadata.prompt_token_count or 0
            candidate_tokens = response.usage_metadata.candidates_token_count or 0
            total_tokens = response.usage_metadata.total_token_count or 0
            cached_tokens = response.usage_metadata.cached_content_token_count or 0

        finish_reason = None
        if response.candidates and len(response.candidates) > 0:
            raw_reason = response.candidates[0].finish_reason
            finish_reason = str(raw_reason) if raw_reason is not None else None

        return cls(
            text=text,
            parsed=parsed,
            raw=response,
            prompt_tokens=prompt_tokens,
            candidate_tokens=candidate_tokens,
            total_tokens=total_tokens,
            cached_content_tokens=cached_tokens,
            finish_reason=finish_reason,
            model_version=response.model_version,
        )


@dataclass
class TokenCountResult:
    """Result of token counting operation."""
    total_tokens: int
    cached_content_tokens: int = 0
    raw: Optional[types.CountTokensResponse] = None

    def __int__(self) -> int:
        return self.total_tokens

    def __repr__(self) -> str:
        return f"TokenCountResult(total_tokens={self.total_tokens}, cached={self.cached_content_tokens})"


def extract_json_string(text: str) -> str:
    """Extract clean JSON payload from LLM text output, stripping markdown code blocks."""
    if not text:
        return ""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        # Drop leading ``` or ```json
        if lines and lines[0].strip().startswith("```"):
            lines = lines[1:]
        # Drop trailing ```
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return cleaned


def _detect_image_mime_from_bytes(data: bytes) -> str:
    """Heuristically identify image MIME type from initial header bytes."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    elif data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    elif data.startswith(b"GIF87a") or data.startswith(b"GIF89a"):
        return "image/gif"
    elif data.startswith(b"RIFF") and len(data) >= 12 and data[8:12] == b"WEBP":
        return "image/webp"
    elif data.startswith(b"BM"):
        return "image/bmp"
    return "image/jpeg"


def prepare_image_part(
    image: Union[str, Path, bytes, Any],
    mime_type: Optional[str] = None,
) -> types.Part:
    """Convert an image (path, bytes, base64 URI, Cloud URI, or PIL Image) into a types.Part.

    Args:
        image: Local file path, raw bytes, data URI string, gs:// URI, or PIL.Image.
        mime_type: Optional explicit MIME type override (e.g. 'image/png').

    Returns:
        A types.Part configured for Gemini multimodal ingestion.
    """
    if isinstance(image, types.Part):
        return image

    # Handle string or Path
    if isinstance(image, (str, Path)):
        image_str = str(image).strip()

        # Google Cloud Storage URI
        if image_str.startswith("gs://"):
            guessed_mime = mime_type or mimetypes.guess_type(image_str)[0] or "image/jpeg"
            return types.Part.from_uri(file_uri=image_str, mime_type=guessed_mime)

        # Base64 data URI (e.g. data:image/png;base64,iVBORw0KGgo...)
        if image_str.startswith("data:"):
            try:
                header, encoded = image_str.split(",", 1)
                detected_mime = header.split(";")[0].replace("data:", "").strip()
                raw_bytes = base64.b64decode(encoded)
                final_mime = mime_type or detected_mime or "image/jpeg"
                return types.Part.from_bytes(data=raw_bytes, mime_type=final_mime)
            except Exception as exc:
                raise ValueError(f"Failed to parse base64 data URI: {exc}") from exc

        # Local filesystem path
        path = Path(image_str)
        if path.is_file():
            data = path.read_bytes()
            guessed_mime = mime_type or mimetypes.guess_type(path.name)[0] or _detect_image_mime_from_bytes(data)
            return types.Part.from_bytes(data=data, mime_type=guessed_mime)

        # Check for raw base64 string
        try:
            raw_bytes = base64.b64decode(image_str, validate=True)
            if len(raw_bytes) > 8:
                final_mime = mime_type or _detect_image_mime_from_bytes(raw_bytes)
                return types.Part.from_bytes(data=raw_bytes, mime_type=final_mime)
        except Exception:
            pass

        raise FileNotFoundError(f"Image file does not exist: {image_str}")

    # Handle raw bytes
    if isinstance(image, bytes):
        final_mime = mime_type or _detect_image_mime_from_bytes(image)
        return types.Part.from_bytes(data=image, mime_type=final_mime)

    # Handle PIL.Image.Image
    if PIL_AVAILABLE and isinstance(image, Image.Image):
        buf = io.BytesIO()
        img_format = (image.format or "PNG").upper()
        if img_format not in ("PNG", "JPEG", "WEBP", "GIF"):
            img_format = "PNG"
        image.save(buf, format=img_format)
        buf_bytes = buf.getvalue()
        final_mime = mime_type or f"image/{img_format.lower()}"
        return types.Part.from_bytes(data=buf_bytes, mime_type=final_mime)

    raise TypeError(f"Unsupported image type: {type(image)}. Expected Path, str, bytes, or PIL Image.")


def create_safety_settings(
    level: Union[SafetyPreset, str] = SafetyPreset.DEFAULT,
) -> List[types.SafetySetting]:
    """Create a list of SafetySetting objects for a preset level.

    Args:
        level: SafetyPreset enum or string ("off", "block_none", "default", "strict", "permissive").

    Returns:
        List of types.SafetySetting configurations.
    """
    lvl = level.value.lower() if isinstance(level, Enum) else str(level).strip().lower()

    if lvl == "default":
        return []

    categories = [
        types.HarmCategory.HARM_CATEGORY_HARASSMENT,
        types.HarmCategory.HARM_CATEGORY_HATE_SPEECH,
        types.HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT,
        types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT,
        types.HarmCategory.HARM_CATEGORY_CIVIC_INTEGRITY,
    ]

    if lvl in ("off", "block_none", "none"):
        threshold = types.HarmBlockThreshold.BLOCK_NONE
    elif lvl in ("strict", "high", "block_low"):
        threshold = types.HarmBlockThreshold.BLOCK_LOW_AND_ABOVE
    elif lvl in ("permissive", "block_only_high"):
        threshold = types.HarmBlockThreshold.BLOCK_ONLY_HIGH
    elif lvl in ("medium", "block_medium"):
        threshold = types.HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE
    else:
        logger.warning("Unrecognized safety preset '%s'; using SDK defaults", level)
        return []

    return [types.SafetySetting(category=cat, threshold=threshold) for cat in categories]


def _is_transient_error(exc: BaseException) -> bool:
    """Evaluate whether an exception is transient and eligible for retry."""
    if isinstance(exc, (ConnectionError, TimeoutError, OSError)):
        return True

    # Check google.genai errors
    if isinstance(exc, errors.APIError):
        code = getattr(exc, "code", None)
        if code in (408, 429, 500, 502, 503, 504):
            return True
        status = str(getattr(exc, "status", "")).upper()
        if status in ("RESOURCE_EXHAUSTED", "UNAVAILABLE", "DEADLINE_EXCEEDED", "INTERNAL"):
            return True

    status_code = getattr(exc, "status_code", None) or getattr(exc, "status", None)
    if isinstance(status_code, int) and status_code in (408, 429, 500, 502, 503, 504):
        return True

    # String heuristic checks
    msg = str(exc).lower()
    transient_indicators = (
        "429",
        "rate limit",
        "resource_exhausted",
        "quota",
        "too many requests",
        "overloaded",
        "503",
        "unavailable",
        "timeout",
        "timed out",
        "connection reset",
        "broken pipe",
        "server disconnected",
    )
    return any(indicator in msg for indicator in transient_indicators)


def _compute_backoff_delay(
    attempt: int,
    initial_delay: float,
    max_delay: float,
    backoff_factor: float,
    jitter: bool = True,
) -> float:
    """Calculate delay with exponential backoff and full jitter."""
    raw_delay = initial_delay * (backoff_factor ** attempt)
    capped_delay = min(max_delay, raw_delay)
    if jitter:
        return random.uniform(0.0, capped_delay)
    return capped_delay


class GeminiClient:
    """Dedicated Google Gemini client powered by the official google-genai SDK.

    Provides high-level ergonomics for text generation, structured JSON,
    multimodal vision, streaming, token counting, and async operations with
    built-in exponential backoff retry.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[Union[str, GeminiModel]] = None,
        system_instruction: Optional[str] = None,
        safety_settings: Optional[Union[List[types.SafetySetting], List[Dict[str, Any]], str, SafetyPreset]] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        top_k: Optional[int] = None,
        max_output_tokens: Optional[int] = None,
        max_retries: int = 3,
        initial_delay: float = 1.0,
        max_delay: float = 60.0,
        backoff_factor: float = 2.0,
        jitter: bool = True,
        vertexai: Optional[bool] = None,
        project: Optional[str] = None,
        location: Optional[str] = None,
        http_options: Optional[types.HttpOptions] = None,
        client: Optional[genai.Client] = None,
    ):
        """Initialize the Gemini client.

        Args:
            api_key: Gemini/Google API key. If omitted, resolved from environment or settings.
            model: Default model to use (defaults to GEMINI_MODEL env or gemini-2.5-flash).
            system_instruction: Default system prompt for all generation calls.
            safety_settings: Default safety settings or preset name.
            temperature: Default sampling temperature (0.0 to 2.0).
            top_p: Default nucleus sampling probability.
            top_k: Default top-k sampling parameter.
            max_output_tokens: Default max token generation limit.
            max_retries: Maximum exponential backoff retry attempts for transient errors.
            initial_delay: Base initial retry delay in seconds.
            max_delay: Maximum retry delay cap in seconds.
            backoff_factor: Multiplier for exponential backoff curve.
            jitter: Whether to add random jitter to retry delays.
            vertexai: Whether to use Vertex AI instead of Google AI Studio.
            project: Google Cloud project ID for Vertex AI.
            location: Google Cloud region location for Vertex AI.
            http_options: Optional custom HttpOptions for the client.
            client: Optional pre-configured genai.Client instance.
        """
        # Resolve API Key
        self.api_key = self._resolve_api_key(api_key)

        # Configure underlying google-genai Client
        if client is not None:
            self._client = client
        else:
            client_args: Dict[str, Any] = {}
            if self.api_key:
                client_args["api_key"] = self.api_key
            if vertexai is not None:
                client_args["vertexai"] = vertexai
            if project is not None:
                client_args["project"] = project
            if location is not None:
                client_args["location"] = location
            if http_options is not None:
                client_args["http_options"] = http_options

            self._client = genai.Client(**client_args)

        # Model resolution
        self.default_model = self._resolve_initial_model(model)

        # Generation defaults
        self.default_system_instruction = system_instruction
        self.default_safety_settings = safety_settings
        self.default_temperature = temperature
        self.default_top_p = top_p
        self.default_top_k = top_k
        self.default_max_output_tokens = max_output_tokens

        # Retry configuration
        self.max_retries = max(0, max_retries)
        self.initial_delay = max(0.1, initial_delay)
        self.max_delay = max(self.initial_delay, max_delay)
        self.backoff_factor = max(1.1, backoff_factor)
        self.jitter = jitter

    @property
    def client(self) -> genai.Client:
        """Access the underlying synchronous google-genai Client."""
        return self._client

    @property
    def async_client(self) -> Any:
        """Access the underlying asynchronous google-genai Client (client.aio)."""
        return self._client.aio

    # -------------------------------------------------------------------------
    # Internal Helpers
    # -------------------------------------------------------------------------

    def _resolve_api_key(self, api_key: Optional[str]) -> Optional[str]:
        """Resolve API key from parameter, environment variables, or settings."""
        if api_key and api_key.strip():
            return api_key.strip()

        env_candidates = ["GEMINI_API_KEY", "GOOGLE_API_KEY"]
        for cand in env_candidates:
            val = os.getenv(cand)
            if val and val.strip():
                return val.strip()

        if get_settings is not None:
            try:
                st = get_settings()
                val = st.get_api_key("gemini") or st.get_api_key("google")
                if val:
                    return val
            except Exception:
                pass

        return None

    def _resolve_initial_model(self, model: Optional[Union[str, GeminiModel]]) -> str:
        """Resolve the default model string."""
        if model is not None:
            return model.value if isinstance(model, Enum) else str(model).strip()

        env_model = os.getenv("GEMINI_MODEL") or os.getenv("GOOGLE_MODEL")
        if env_model and env_model.strip():
            return env_model.strip()

        return GeminiModel.DEFAULT.value

    def _resolve_model(self, model: Optional[Union[str, GeminiModel]]) -> str:
        """Resolve per-request model override, falling back to default."""
        if model is not None:
            return model.value if isinstance(model, Enum) else str(model).strip()
        return self.default_model

    def _resolve_safety_settings(
        self,
        safety_settings: Optional[Union[List[types.SafetySetting], List[Dict[str, Any]], str, SafetyPreset]],
    ) -> Optional[List[types.SafetySetting]]:
        """Normalize safety settings from presets, dicts, or types.SafetySetting objects."""
        target = safety_settings if safety_settings is not None else self.default_safety_settings
        if target is None:
            return None

        if isinstance(target, (SafetyPreset, str)):
            return create_safety_settings(target)

        if isinstance(target, list):
            result: List[types.SafetySetting] = []
            for item in target:
                if isinstance(item, types.SafetySetting):
                    result.append(item)
                elif isinstance(item, dict):
                    result.append(types.SafetySetting(**item))
                else:
                    logger.warning("Ignoring invalid safety setting element: %s", item)
            return result

        return None

    def _prepare_contents(
        self,
        prompt: Union[str, List[Any], types.Content, types.Part],
        images: Optional[Union[str, Path, bytes, Any, List[Any]]] = None,
    ) -> Union[str, List[Any]]:
        """Assemble contents payload, integrating prompt text and vision inputs."""
        parts: List[Any] = []

        if isinstance(prompt, str):
            parts.append(prompt)
        elif isinstance(prompt, list):
            parts.extend(prompt)
        elif isinstance(prompt, (types.Content, types.Part)):
            parts.append(prompt)
        else:
            parts.append(str(prompt))

        if images is not None:
            img_list = images if isinstance(images, list) else [images]
            for img in img_list:
                if isinstance(img, (types.Part, types.Content)):
                    parts.append(img)
                else:
                    parts.append(prepare_image_part(img))

        if len(parts) == 1 and isinstance(parts[0], str):
            return parts[0]

        return parts

    def _build_config(
        self,
        system_instruction: Optional[str] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        top_k: Optional[int] = None,
        max_output_tokens: Optional[int] = None,
        stop_sequences: Optional[List[str]] = None,
        safety_settings: Optional[Union[List[types.SafetySetting], List[Dict[str, Any]], str, SafetyPreset]] = None,
        response_mime_type: Optional[str] = None,
        response_schema: Optional[Any] = None,
        thinking_budget: Optional[int] = None,
        seed: Optional[int] = None,
        config: Optional[types.GenerateContentConfig] = None,
    ) -> types.GenerateContentConfig:
        """Construct GenerateContentConfig with parameter overrides and schema management."""
        if config is not None:
            # Shallow clone if caller passed an existing config object
            config_dict = config.model_dump(exclude_unset=True)
        else:
            config_dict = {}

        # System instructions
        sys_inst = system_instruction if system_instruction is not None else self.default_system_instruction
        if sys_inst is not None:
            config_dict["system_instruction"] = sys_inst

        # Hyperparameters
        temp = temperature if temperature is not None else self.default_temperature
        if temp is not None:
            config_dict["temperature"] = temp

        p = top_p if top_p is not None else self.default_top_p
        if p is not None:
            config_dict["top_p"] = p

        k = top_k if top_k is not None else self.default_top_k
        if k is not None:
            config_dict["top_k"] = k

        max_tokens = max_output_tokens if max_output_tokens is not None else self.default_max_output_tokens
        if max_tokens is not None:
            config_dict["max_output_tokens"] = max_tokens

        if stop_sequences is not None:
            config_dict["stop_sequences"] = stop_sequences

        if seed is not None:
            config_dict["seed"] = seed

        # Safety settings
        resolved_safety = self._resolve_safety_settings(safety_settings)
        if resolved_safety:
            config_dict["safety_settings"] = resolved_safety

        # Thinking budget
        if thinking_budget is not None and hasattr(types, "ThinkingConfig"):
            config_dict["thinking_config"] = types.ThinkingConfig(thinking_budget=thinking_budget)

        # Structured JSON handling
        if response_schema is not None:
            config_dict["response_schema"] = response_schema
            config_dict["response_mime_type"] = "application/json"
        elif response_mime_type is not None:
            config_dict["response_mime_type"] = response_mime_type

        return types.GenerateContentConfig(**config_dict)

    def _parse_structured_output(
        self,
        text: str,
        response_schema: Any,
    ) -> Any:
        """Parse text response into validated Pydantic model or JSON dictionary."""
        cleaned = extract_json_string(text)
        if not cleaned:
            raise ValueError("Empty or whitespace-only response received when structured JSON was expected.")

        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            logger.error("JSON parsing failed for Gemini output: %s\nOutput text: %s", exc, text)
            raise ValueError(f"Gemini returned invalid JSON: {exc}") from exc

        if PYDANTIC_AVAILABLE and inspect.isclass(response_schema) and issubclass(response_schema, BaseModel):
            try:
                return response_schema.model_validate(data)
            except Exception as exc:
                logger.error("Pydantic validation failed for schema %s: %s", response_schema.__name__, exc)
                raise

        return data

    def _execute_with_retry(
        self,
        fn: Callable[..., T],
        *args: Any,
        **kwargs: Any,
    ) -> T:
        """Execute a synchronous operation with exponential backoff and jitter."""
        attempt = 0
        while True:
            try:
                return fn(*args, **kwargs)
            except Exception as exc:
                if not _is_transient_error(exc) or attempt >= self.max_retries:
                    if attempt >= self.max_retries:
                        logger.error(
                            "Gemini sync operation exhausted %d retries: %s (%s)",
                            self.max_retries,
                            type(exc).__name__,
                            exc,
                        )
                    raise

                delay = _compute_backoff_delay(
                    attempt=attempt,
                    initial_delay=self.initial_delay,
                    max_delay=self.max_delay,
                    backoff_factor=self.backoff_factor,
                    jitter=self.jitter,
                )
                logger.warning(
                    "Gemini transient error on attempt %d/%d (%s: %s). Retrying in %.2fs...",
                    attempt + 1,
                    self.max_retries,
                    type(exc).__name__,
                    exc,
                    delay,
                )
                time.sleep(delay)
                attempt += 1

    async def _execute_with_retry_async(
        self,
        fn: Callable[..., Awaitable[T]],
        *args: Any,
        **kwargs: Any,
    ) -> T:
        """Execute an asynchronous coroutine with exponential backoff and jitter."""
        attempt = 0
        while True:
            try:
                return await fn(*args, **kwargs)
            except Exception as exc:
                if not _is_transient_error(exc) or attempt >= self.max_retries:
                    if attempt >= self.max_retries:
                        logger.error(
                            "Gemini async operation exhausted %d retries: %s (%s)",
                            self.max_retries,
                            type(exc).__name__,
                            exc,
                        )
                    raise

                delay = _compute_backoff_delay(
                    attempt=attempt,
                    initial_delay=self.initial_delay,
                    max_delay=self.max_delay,
                    backoff_factor=self.backoff_factor,
                    jitter=self.jitter,
                )
                logger.warning(
                    "Gemini async transient error on attempt %d/%d (%s: %s). Retrying in %.2fs...",
                    attempt + 1,
                    self.max_retries,
                    type(exc).__name__,
                    exc,
                    delay,
                )
                await asyncio.sleep(delay)
                attempt += 1

    # -------------------------------------------------------------------------
    # Synchronous Methods
    # -------------------------------------------------------------------------

    def generate(
        self,
        prompt: Union[str, List[Any], types.Content],
        model: Optional[Union[str, GeminiModel]] = None,
        system_instruction: Optional[str] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        top_k: Optional[int] = None,
        max_output_tokens: Optional[int] = None,
        stop_sequences: Optional[List[str]] = None,
        safety_settings: Optional[Union[List[types.SafetySetting], List[Dict[str, Any]], str, SafetyPreset]] = None,
        response_mime_type: Optional[str] = None,
        response_schema: Optional[Any] = None,
        images: Optional[Union[str, Path, bytes, Any, List[Any]]] = None,
        thinking_budget: Optional[int] = None,
        seed: Optional[int] = None,
        config: Optional[types.GenerateContentConfig] = None,
        **kwargs: Any,
    ) -> GeminiResponse:
        """Generate content from Gemini with text and optional multimodal inputs.

        Args:
            prompt: Text prompt or list of Content / Part components.
            model: Model name or GeminiModel enum.
            system_instruction: System prompt for instructions.
            temperature: Sampling temperature.
            top_p: Nucleus sampling factor.
            top_k: Top-k tokens to evaluate.
            max_output_tokens: Maximum token length for response.
            stop_sequences: Tokens that halt generation.
            safety_settings: Safety filter preset or custom settings list.
            response_mime_type: Output MIME type (e.g. 'application/json').
            response_schema: Pydantic model class or JSON schema dict for structured output.
            images: One or more image paths, bytes, PIL images, or URIs.
            thinking_budget: Thinking token budget if model supports reasoning.
            seed: Reproducibility seed.
            config: Pre-built GenerateContentConfig to use/extend.

        Returns:
            GeminiResponse object containing text, parsed object, tokens, and raw metadata.
        """
        model_name = self._resolve_model(model)
        contents = self._prepare_contents(prompt, images=images)
        gen_config = self._build_config(
            system_instruction=system_instruction,
            temperature=temperature,
            top_p=top_p,
            top_k=top_k,
            max_output_tokens=max_output_tokens,
            stop_sequences=stop_sequences,
            safety_settings=safety_settings,
            response_mime_type=response_mime_type,
            response_schema=response_schema,
            thinking_budget=thinking_budget,
            seed=seed,
            config=config,
        )

        response = self._execute_with_retry(
            self.client.models.generate_content,
            model=model_name,
            contents=contents,
            config=gen_config,
            **kwargs,
        )

        parsed_obj = None
        if response_schema is not None:
            if getattr(response, "parsed", None) is not None:
                parsed_obj = response.parsed
            else:
                parsed_obj = self._parse_structured_output(response.text or "", response_schema)
        elif response_mime_type == "application/json" and response.text:
            try:
                parsed_obj = json.loads(extract_json_string(response.text))
            except Exception:
                pass

        return GeminiResponse.from_genai_response(response, parsed_override=parsed_obj)

    def generate_text(
        self,
        prompt: Union[str, List[Any], types.Content],
        **kwargs: Any,
    ) -> str:
        """Convenience method returning plain text string from Gemini."""
        response = self.generate(prompt, **kwargs)
        return response.text

    def generate_structured(
        self,
        prompt: Union[str, List[Any]],
        response_schema: Union[Type[T], Dict[str, Any], Any],
        model: Optional[Union[str, GeminiModel]] = None,
        system_instruction: Optional[str] = None,
        temperature: Optional[float] = None,
        images: Optional[Union[str, Path, bytes, Any, List[Any]]] = None,
        **kwargs: Any,
    ) -> T:
        """Generate structured data adhering to a Pydantic model or JSON schema.

        Args:
            prompt: Text instruction or content list.
            response_schema: Pydantic model class or JSON schema dict.
            model: Gemini model name.
            system_instruction: System prompt.
            temperature: Sampling temperature.
            images: Optional image inputs.

        Returns:
            Validated Pydantic model instance or parsed JSON dictionary.
        """
        response = self.generate(
            prompt=prompt,
            response_schema=response_schema,
            response_mime_type="application/json",
            model=model,
            system_instruction=system_instruction,
            temperature=temperature,
            images=images,
            **kwargs,
        )
        if response.parsed is not None:
            return response.parsed
        return self._parse_structured_output(response.text, response_schema)

    def generate_vision(
        self,
        prompt: str,
        images: Union[str, Path, bytes, Any, List[Any]],
        model: Optional[Union[str, GeminiModel]] = None,
        system_instruction: Optional[str] = None,
        temperature: Optional[float] = None,
        response_schema: Optional[Any] = None,
        **kwargs: Any,
    ) -> GeminiResponse:
        """Generate content from image inputs and text prompt."""
        return self.generate(
            prompt=prompt,
            images=images,
            model=model,
            system_instruction=system_instruction,
            temperature=temperature,
            response_schema=response_schema,
            **kwargs,
        )

    def stream(
        self,
        prompt: Union[str, List[Any], types.Content],
        model: Optional[Union[str, GeminiModel]] = None,
        system_instruction: Optional[str] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        top_k: Optional[int] = None,
        max_output_tokens: Optional[int] = None,
        safety_settings: Optional[Union[List[types.SafetySetting], List[Dict[str, Any]], str, SafetyPreset]] = None,
        images: Optional[Union[str, Path, bytes, Any, List[Any]]] = None,
        thinking_budget: Optional[int] = None,
        seed: Optional[int] = None,
        config: Optional[types.GenerateContentConfig] = None,
        **kwargs: Any,
    ) -> Iterator[str]:
        """Stream generated text chunk by chunk.

        Yields:
            Individual text tokens/chunks as they are streamed.
        """
        model_name = self._resolve_model(model)
        contents = self._prepare_contents(prompt, images=images)
        gen_config = self._build_config(
            system_instruction=system_instruction,
            temperature=temperature,
            top_p=top_p,
            top_k=top_k,
            max_output_tokens=max_output_tokens,
            safety_settings=safety_settings,
            thinking_budget=thinking_budget,
            seed=seed,
            config=config,
        )

        stream_response = self._execute_with_retry(
            self.client.models.generate_content_stream,
            model=model_name,
            contents=contents,
            config=gen_config,
            **kwargs,
        )

        for chunk in stream_response:
            if chunk.text:
                yield chunk.text

    def generate_stream(
        self,
        prompt: Union[str, List[Any], types.Content],
        model: Optional[Union[str, GeminiModel]] = None,
        system_instruction: Optional[str] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        top_k: Optional[int] = None,
        max_output_tokens: Optional[int] = None,
        safety_settings: Optional[Union[List[types.SafetySetting], List[Dict[str, Any]], str, SafetyPreset]] = None,
        images: Optional[Union[str, Path, bytes, Any, List[Any]]] = None,
        thinking_budget: Optional[int] = None,
        seed: Optional[int] = None,
        config: Optional[types.GenerateContentConfig] = None,
        **kwargs: Any,
    ) -> Iterator[types.GenerateContentResponse]:
        """Stream raw GenerateContentResponse chunks from Gemini."""
        model_name = self._resolve_model(model)
        contents = self._prepare_contents(prompt, images=images)
        gen_config = self._build_config(
            system_instruction=system_instruction,
            temperature=temperature,
            top_p=top_p,
            top_k=top_k,
            max_output_tokens=max_output_tokens,
            safety_settings=safety_settings,
            thinking_budget=thinking_budget,
            seed=seed,
            config=config,
        )

        stream_response = self._execute_with_retry(
            self.client.models.generate_content_stream,
            model=model_name,
            contents=contents,
            config=gen_config,
            **kwargs,
        )

        for chunk in stream_response:
            yield chunk

    def count_tokens(
        self,
        prompt: Union[str, List[Any], types.Content, types.Part],
        model: Optional[Union[str, GeminiModel]] = None,
        images: Optional[Union[str, Path, bytes, Any, List[Any]]] = None,
        config: Optional[types.CountTokensConfig] = None,
        **kwargs: Any,
    ) -> TokenCountResult:
        """Count input tokens for text, images, and multimodal content."""
        model_name = self._resolve_model(model)
        contents = self._prepare_contents(prompt, images=images)

        response = self._execute_with_retry(
            self.client.models.count_tokens,
            model=model_name,
            contents=contents,
            config=config,
            **kwargs,
        )

        return TokenCountResult(
            total_tokens=getattr(response, "total_tokens", 0) or 0,
            cached_content_tokens=getattr(response, "cached_content_token_count", 0) or 0,
            raw=response,
        )

    # -------------------------------------------------------------------------
    # Asynchronous Methods
    # -------------------------------------------------------------------------

    async def generate_async(
        self,
        prompt: Union[str, List[Any], types.Content],
        model: Optional[Union[str, GeminiModel]] = None,
        system_instruction: Optional[str] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        top_k: Optional[int] = None,
        max_output_tokens: Optional[int] = None,
        stop_sequences: Optional[List[str]] = None,
        safety_settings: Optional[Union[List[types.SafetySetting], List[Dict[str, Any]], str, SafetyPreset]] = None,
        response_mime_type: Optional[str] = None,
        response_schema: Optional[Any] = None,
        images: Optional[Union[str, Path, bytes, Any, List[Any]]] = None,
        thinking_budget: Optional[int] = None,
        seed: Optional[int] = None,
        config: Optional[types.GenerateContentConfig] = None,
        **kwargs: Any,
    ) -> GeminiResponse:
        """Asynchronously generate content from Gemini with text and optional multimodal inputs."""
        model_name = self._resolve_model(model)
        contents = self._prepare_contents(prompt, images=images)
        gen_config = self._build_config(
            system_instruction=system_instruction,
            temperature=temperature,
            top_p=top_p,
            top_k=top_k,
            max_output_tokens=max_output_tokens,
            stop_sequences=stop_sequences,
            safety_settings=safety_settings,
            response_mime_type=response_mime_type,
            response_schema=response_schema,
            thinking_budget=thinking_budget,
            seed=seed,
            config=config,
        )

        response = await self._execute_with_retry_async(
            self.async_client.models.generate_content,
            model=model_name,
            contents=contents,
            config=gen_config,
            **kwargs,
        )

        parsed_obj = None
        if response_schema is not None:
            if getattr(response, "parsed", None) is not None:
                parsed_obj = response.parsed
            else:
                parsed_obj = self._parse_structured_output(response.text or "", response_schema)
        elif response_mime_type == "application/json" and response.text:
            try:
                parsed_obj = json.loads(extract_json_string(response.text))
            except Exception:
                pass

        return GeminiResponse.from_genai_response(response, parsed_override=parsed_obj)

    async def generate_text_async(
        self,
        prompt: Union[str, List[Any], types.Content],
        **kwargs: Any,
    ) -> str:
        """Asynchronously return plain text string from Gemini."""
        response = await self.generate_async(prompt, **kwargs)
        return response.text

    async def generate_structured_async(
        self,
        prompt: Union[str, List[Any]],
        response_schema: Union[Type[T], Dict[str, Any], Any],
        model: Optional[Union[str, GeminiModel]] = None,
        system_instruction: Optional[str] = None,
        temperature: Optional[float] = None,
        images: Optional[Union[str, Path, bytes, Any, List[Any]]] = None,
        **kwargs: Any,
    ) -> T:
        """Asynchronously generate structured data adhering to a Pydantic model or JSON schema."""
        response = await self.generate_async(
            prompt=prompt,
            response_schema=response_schema,
            response_mime_type="application/json",
            model=model,
            system_instruction=system_instruction,
            temperature=temperature,
            images=images,
            **kwargs,
        )
        if response.parsed is not None:
            return response.parsed
        return self._parse_structured_output(response.text, response_schema)

    async def generate_vision_async(
        self,
        prompt: str,
        images: Union[str, Path, bytes, Any, List[Any]],
        model: Optional[Union[str, GeminiModel]] = None,
        system_instruction: Optional[str] = None,
        temperature: Optional[float] = None,
        response_schema: Optional[Any] = None,
        **kwargs: Any,
    ) -> GeminiResponse:
        """Asynchronously generate content from image inputs and text prompt."""
        return await self.generate_async(
            prompt=prompt,
            images=images,
            model=model,
            system_instruction=system_instruction,
            temperature=temperature,
            response_schema=response_schema,
            **kwargs,
        )

    async def stream_async(
        self,
        prompt: Union[str, List[Any], types.Content],
        model: Optional[Union[str, GeminiModel]] = None,
        system_instruction: Optional[str] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        top_k: Optional[int] = None,
        max_output_tokens: Optional[int] = None,
        safety_settings: Optional[Union[List[types.SafetySetting], List[Dict[str, Any]], str, SafetyPreset]] = None,
        images: Optional[Union[str, Path, bytes, Any, List[Any]]] = None,
        thinking_budget: Optional[int] = None,
        seed: Optional[int] = None,
        config: Optional[types.GenerateContentConfig] = None,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        """Asynchronously stream generated text chunk by chunk."""
        model_name = self._resolve_model(model)
        contents = self._prepare_contents(prompt, images=images)
        gen_config = self._build_config(
            system_instruction=system_instruction,
            temperature=temperature,
            top_p=top_p,
            top_k=top_k,
            max_output_tokens=max_output_tokens,
            safety_settings=safety_settings,
            thinking_budget=thinking_budget,
            seed=seed,
            config=config,
        )

        stream_response = await self._execute_with_retry_async(
            self.async_client.models.generate_content_stream,
            model=model_name,
            contents=contents,
            config=gen_config,
            **kwargs,
        )

        async for chunk in stream_response:
            if chunk.text:
                yield chunk.text

    async def generate_stream_async(
        self,
        prompt: Union[str, List[Any], types.Content],
        model: Optional[Union[str, GeminiModel]] = None,
        system_instruction: Optional[str] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        top_k: Optional[int] = None,
        max_output_tokens: Optional[int] = None,
        safety_settings: Optional[Union[List[types.SafetySetting], List[Dict[str, Any]], str, SafetyPreset]] = None,
        images: Optional[Union[str, Path, bytes, Any, List[Any]]] = None,
        thinking_budget: Optional[int] = None,
        seed: Optional[int] = None,
        config: Optional[types.GenerateContentConfig] = None,
        **kwargs: Any,
    ) -> AsyncIterator[types.GenerateContentResponse]:
        """Asynchronously stream raw GenerateContentResponse chunks from Gemini."""
        model_name = self._resolve_model(model)
        contents = self._prepare_contents(prompt, images=images)
        gen_config = self._build_config(
            system_instruction=system_instruction,
            temperature=temperature,
            top_p=top_p,
            top_k=top_k,
            max_output_tokens=max_output_tokens,
            safety_settings=safety_settings,
            thinking_budget=thinking_budget,
            seed=seed,
            config=config,
        )

        stream_response = await self._execute_with_retry_async(
            self.async_client.models.generate_content_stream,
            model=model_name,
            contents=contents,
            config=gen_config,
            **kwargs,
        )

        async for chunk in stream_response:
            yield chunk

    async def count_tokens_async(
        self,
        prompt: Union[str, List[Any], types.Content, types.Part],
        model: Optional[Union[str, GeminiModel]] = None,
        images: Optional[Union[str, Path, bytes, Any, List[Any]]] = None,
        config: Optional[types.CountTokensConfig] = None,
        **kwargs: Any,
    ) -> TokenCountResult:
        """Asynchronously count input tokens for text, images, and multimodal content."""
        model_name = self._resolve_model(model)
        contents = self._prepare_contents(prompt, images=images)

        response = await self._execute_with_retry_async(
            self.async_client.models.count_tokens,
            model=model_name,
            contents=contents,
            config=config,
            **kwargs,
        )

        return TokenCountResult(
            total_tokens=getattr(response, "total_tokens", 0) or 0,
            cached_content_tokens=getattr(response, "cached_content_token_count", 0) or 0,
            raw=response,
        )


_default_gemini_client: Optional[GeminiClient] = None


def get_gemini_client(
    api_key: Optional[str] = None,
    model: Optional[Union[str, GeminiModel]] = None,
    force_new: bool = False,
    **kwargs: Any,
) -> GeminiClient:
    """Retrieve or create a singleton GeminiClient instance."""
    global _default_gemini_client
    if _default_gemini_client is None or force_new:
        _default_gemini_client = GeminiClient(api_key=api_key, model=model, **kwargs)
    return _default_gemini_client


__all__ = [
    "GeminiClient",
    "GeminiModel",
    "SafetyPreset",
    "GeminiResponse",
    "TokenCountResult",
    "create_safety_settings",
    "prepare_image_part",
    "extract_json_string",
    "get_gemini_client",
]
