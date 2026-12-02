"""
Unified LLM router providing a single, consistent interface to multiple providers.

Supported providers:
- Gemini (via google.genai)
- OpenAI (via openai)
- Anthropic (via anthropic)
- Groq (via groq)
- Ollama (via requests)
- OpenRouter (via requests)

Key capabilities:
- Synchronous and asynchronous completion (complete, acomplete)
- Multi-turn conversation chat (chat, achat)
- Token streaming (stream, astream)
- Provider auto-detection from environment variables
- Cascading fallback across available providers
- Normalized LLMResponse dataclass
- Lazy SDK imports with graceful error handling
- Thread-safe singleton router instance (llm)
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
import json
import logging
import os
import threading
from typing import (
    Any,
    AsyncIterator,
    Dict,
    Iterator,
    List,
    Optional,
    Sequence,
    Tuple,
    Union,
)

logger = logging.getLogger("ai_platform.llm.router")


@dataclass
class LLMResponse:
    """Standardized response dataclass returned by all LLM operations."""

    text: str
    model: str
    provider: str
    usage: Dict[str, Any] = field(default_factory=dict)
    raw: Any = None

    def __str__(self) -> str:
        return self.text

    @property
    def content(self) -> str:
        """Alias for text for broad compatibility with agent frameworks."""
        return self.text


class LLMRouter:
    """
    Thread-safe unified router for routing prompts and conversations
    to various LLM providers with automatic fallback and auto-detection.
    """

    _instance: Optional["LLMRouter"] = None
    _lock: threading.Lock = threading.Lock()

    KNOWN_PROVIDERS: Tuple[str, ...] = (
        "gemini",
        "openai",
        "anthropic",
        "groq",
        "ollama",
        "openrouter",
    )

    DEFAULT_MODELS: Dict[str, str] = {
        "gemini": "gemini-2.5-flash",
        "openai": "gpt-4o",
        "anthropic": "claude-3-7-sonnet-latest",
        "groq": "llama-3.3-70b-versatile",
        "ollama": "llama3.2",
        "openrouter": "meta-llama/llama-3.3-70b-instruct",
    }

    ENV_KEY_MAP: Dict[str, List[str]] = {
        "gemini": ["GEMINI_API_KEY", "GOOGLE_API_KEY"],
        "openai": ["OPENAI_API_KEY"],
        "anthropic": ["ANTHROPIC_API_KEY"],
        "groq": ["GROQ_API_KEY"],
        "openrouter": ["OPENROUTER_API_KEY"],
        "ollama": ["OLLAMA_HOST", "OLLAMA_BASE_URL"],
    }

    ENV_MODEL_MAP: Dict[str, str] = {
        "gemini": "GEMINI_MODEL",
        "openai": "OPENAI_MODEL",
        "anthropic": "ANTHROPIC_MODEL",
        "groq": "GROQ_MODEL",
        "openrouter": "OPENROUTER_MODEL",
        "ollama": "OLLAMA_MODEL",
    }

    DEFAULT_PRIORITY: Tuple[str, ...] = (
        "gemini",
        "openai",
        "anthropic",
        "groq",
        "openrouter",
        "ollama",
    )

    def __new__(cls, *args: Any, **kwargs: Any) -> "LLMRouter":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        if getattr(self, "_initialized", False):
            return
        with self._lock:
            if getattr(self, "_initialized", False):
                return
            self._client_cache: Dict[str, Any] = {}
            self._client_cache_lock = threading.Lock()
            self._initialized = True

    # -------------------------------------------------------------------------
    # Provider Auto-Detection & Priority
    # -------------------------------------------------------------------------

    def get_available_providers(self) -> List[str]:
        """
        Detect currently available providers based on configured environment
        variables and installed SDKs.
        """
        available: List[str] = []

        # Gemini
        if any(os.getenv(k) for k in self.ENV_KEY_MAP["gemini"]):
            try:
                from google import genai  # noqa: F401
                available.append("gemini")
            except ImportError:
                pass

        # OpenAI
        if any(os.getenv(k) for k in self.ENV_KEY_MAP["openai"]):
            try:
                import openai  # noqa: F401
                available.append("openai")
            except ImportError:
                pass

        # Anthropic
        if any(os.getenv(k) for k in self.ENV_KEY_MAP["anthropic"]):
            try:
                import anthropic  # noqa: F401
                available.append("anthropic")
            except ImportError:
                pass

        # Groq
        if any(os.getenv(k) for k in self.ENV_KEY_MAP["groq"]):
            try:
                import groq  # noqa: F401
                available.append("groq")
            except ImportError:
                pass

        # OpenRouter
        if any(os.getenv(k) for k in self.ENV_KEY_MAP["openrouter"]):
            try:
                import requests  # noqa: F401
                available.append("openrouter")
            except ImportError:
                pass

        # Ollama
        if any(os.getenv(k) for k in self.ENV_KEY_MAP["ollama"]):
            try:
                import requests  # noqa: F401
                available.append("ollama")
            except ImportError:
                pass

        return available

    def detect_provider(self) -> str:
        """
        Detect preferred or first available provider from environment.
        Priority:
        1. DEFAULT_LLM_PROVIDER or LLM_PROVIDER env variable
        2. First available provider from get_available_providers()
        3. Fallback to 'gemini'
        """
        preferred = os.getenv("DEFAULT_LLM_PROVIDER") or os.getenv("LLM_PROVIDER")
        if preferred and preferred.lower() in self.KNOWN_PROVIDERS:
            return preferred.lower()

        available = self.get_available_providers()
        if available:
            return available[0]

        return "gemini"

    def _get_fallback_chain(self, primary_provider: str) -> List[str]:
        """Generate ordered list of providers to try during cascading fallback."""
        primary = primary_provider.lower().strip()
        chain = [primary]

        # Add detected available providers first
        for p in self.get_available_providers():
            if p not in chain:
                chain.append(p)

        # Add remaining known providers in default priority order
        for p in self.DEFAULT_PRIORITY:
            if p not in chain:
                chain.append(p)

        return chain

    def _resolve_model(
        self,
        provider: str,
        requested_model: Optional[str] = None,
        original_provider: Optional[str] = None,
    ) -> str:
        """Resolve appropriate model name for provider, respecting fallback defaults."""
        env_model_var = self.ENV_MODEL_MAP.get(provider)
        env_model = os.getenv(env_model_var) if env_model_var else None

        if requested_model:
            # If staying on primary provider, keep requested model
            if original_provider is None or provider == original_provider:
                return requested_model

            # If falling back to a different provider, check if model is specific to original provider
            if self._is_provider_specific_model(requested_model, original_provider):
                return env_model or self.DEFAULT_MODELS.get(provider, requested_model)
            return requested_model

        return env_model or self.DEFAULT_MODELS.get(provider, "")

    def _is_provider_specific_model(self, model: str, provider: Optional[str]) -> bool:
        """Check if model string strongly belongs to a specific provider."""
        if not provider:
            return False
        model_lower = model.lower()
        provider_keywords = {
            "gemini": ["gemini"],
            "openai": ["gpt", "o1", "o3", "chatgpt"],
            "anthropic": ["claude"],
            "groq": ["llama", "mixtral", "gemma", "whisper", "deepseek"],
            "ollama": [":"],
            "openrouter": ["/"],
        }
        keywords = provider_keywords.get(provider, [provider])
        return any(k in model_lower for k in keywords)

    # -------------------------------------------------------------------------
    # Client Management & Lazy Imports
    # -------------------------------------------------------------------------

    def _get_client(self, provider: str, async_mode: bool = False) -> Any:
        """Get or initialize cached client for provider."""
        cache_key = f"{provider}_{'async' if async_mode else 'sync'}"
        with self._client_cache_lock:
            if cache_key in self._client_cache:
                return self._client_cache[cache_key]
            client = self._create_client(provider, async_mode=async_mode)
            self._client_cache[cache_key] = client
            return client

    def clear_client_cache(self) -> None:
        """Clear cached SDK clients."""
        with self._client_cache_lock:
            self._client_cache.clear()

    def _create_client(self, provider: str, async_mode: bool = False) -> Any:
        """Instantiate client for provider with lazy SDK import."""
        provider = provider.lower().strip()

        if provider == "gemini":
            try:
                from google import genai
            except ImportError as e:
                raise ImportError(
                    "The 'google-genai' library is required to use the Gemini provider. "
                    "Install it via: pip install google-genai"
                ) from e

            api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
            if not api_key:
                raise ValueError("Neither GEMINI_API_KEY nor GOOGLE_API_KEY environment variable is set.")
            return genai.Client(api_key=api_key)

        elif provider == "openai":
            try:
                from openai import OpenAI, AsyncOpenAI
            except ImportError as e:
                raise ImportError(
                    "The 'openai' library is required to use the OpenAI provider. "
                    "Install it via: pip install openai"
                ) from e

            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                raise ValueError("OPENAI_API_KEY environment variable is not set.")
            base_url = os.getenv("OPENAI_BASE_URL")
            if async_mode:
                return AsyncOpenAI(api_key=api_key, base_url=base_url)
            return OpenAI(api_key=api_key, base_url=base_url)

        elif provider == "anthropic":
            try:
                import anthropic
            except ImportError as e:
                raise ImportError(
                    "The 'anthropic' library is required to use the Anthropic provider. "
                    "Install it via: pip install anthropic"
                ) from e

            api_key = os.getenv("ANTHROPIC_API_KEY")
            if not api_key:
                raise ValueError("ANTHROPIC_API_KEY environment variable is not set.")
            base_url = os.getenv("ANTHROPIC_BASE_URL")
            if async_mode:
                return anthropic.AsyncAnthropic(api_key=api_key, base_url=base_url)
            return anthropic.Anthropic(api_key=api_key, base_url=base_url)

        elif provider == "groq":
            try:
                from groq import Groq, AsyncGroq
            except ImportError as e:
                raise ImportError(
                    "The 'groq' library is required to use the Groq provider. "
                    "Install it via: pip install groq"
                ) from e

            api_key = os.getenv("GROQ_API_KEY")
            if not api_key:
                raise ValueError("GROQ_API_KEY environment variable is not set.")
            base_url = os.getenv("GROQ_BASE_URL")
            if async_mode:
                return AsyncGroq(api_key=api_key, base_url=base_url)
            return Groq(api_key=api_key, base_url=base_url)

        elif provider in ("ollama", "openrouter"):
            try:
                import requests
            except ImportError as e:
                raise ImportError(
                    f"The 'requests' library is required to use provider '{provider}'. "
                    "Install it via: pip install requests"
                ) from e
            return requests.Session()

        else:
            raise ValueError(f"Unsupported provider: '{provider}'. Supported: {self.KNOWN_PROVIDERS}")

    # -------------------------------------------------------------------------
    # Message Normalization Helpers
    # -------------------------------------------------------------------------

    def _normalize_call_args(
        self,
        provider: Optional[Union[str, List[Dict[str, str]]]] = "gemini",
        prompt: Optional[str] = None,
        messages: Optional[List[Dict[str, str]]] = None,
    ) -> Tuple[str, Optional[str], Optional[List[Dict[str, str]]]]:
        """
        Normalizes provider, prompt, and messages arguments across various
        calling conventions (positional, keyword, auto-detection).
        """
        # Case 1: First argument is a list of messages (e.g. llm.chat(messages))
        if isinstance(provider, list):
            messages = provider
            provider = self.detect_provider()

        # Case 2: First argument is prompt text not matching any provider name
        elif (
            isinstance(provider, str)
            and provider.lower().strip() not in self.KNOWN_PROVIDERS
            and prompt is None
        ):
            prompt = provider
            provider = self.detect_provider()

        # Case 3: Provider is None or "auto"
        elif provider is None or (isinstance(provider, str) and provider.lower().strip() == "auto"):
            provider = self.detect_provider()

        elif isinstance(provider, str):
            provider = provider.lower().strip()

        return str(provider), prompt, messages

    def _prepare_messages(
        self,
        prompt: Optional[str] = None,
        messages: Optional[List[Dict[str, str]]] = None,
        system: Optional[str] = None,
    ) -> Tuple[List[Dict[str, str]], Optional[str]]:
        """
        Normalize messages into a standard list and extract system instructions.
        Returns (formatted_messages, effective_system_prompt).
        """
        msgs: List[Dict[str, str]] = []
        effective_system = system

        if messages:
            for m in messages:
                role = m.get("role", "user")
                content = m.get("content", "")
                if role == "system":
                    if not effective_system:
                        effective_system = content
                    else:
                        effective_system = f"{effective_system}\n\n{content}"
                else:
                    msgs.append({"role": role, "content": content})

        if prompt is not None and prompt != "":
            msgs.append({"role": "user", "content": prompt})

        return msgs, effective_system

    # -------------------------------------------------------------------------
    # Provider Implementations - Gemini (google.genai)
    # -------------------------------------------------------------------------

    def _call_gemini(
        self,
        messages: List[Dict[str, str]],
        system: Optional[str],
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
        **kwargs: Any,
    ) -> LLMResponse:
        try:
            from google.genai import types
        except ImportError as e:
            raise ImportError("google-genai is required for Gemini provider.") from e

        client = self._get_client("gemini", async_mode=False)

        config_params: Dict[str, Any] = {
            "temperature": temperature,
            "max_output_tokens": max_tokens,
        }
        if system:
            config_params["system_instruction"] = system
        if json_mode:
            config_params["response_mime_type"] = "application/json"

        if "top_p" in kwargs:
            config_params["top_p"] = kwargs["top_p"]
        if "top_k" in kwargs:
            config_params["top_k"] = kwargs["top_k"]

        config = types.GenerateContentConfig(**config_params)

        contents: List[Any] = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            gemini_role = "model" if role in ("assistant", "model") else "user"
            contents.append(types.Content(role=gemini_role, parts=[types.Part.from_text(text=content)]))

        if not contents:
            contents = [types.Content(role="user", parts=[types.Part.from_text(text="")])]

        response = client.models.generate_content(
            model=model,
            contents=contents,
            config=config,
        )

        text = response.text or ""
        usage: Dict[str, Any] = {}
        if hasattr(response, "usage_metadata") and response.usage_metadata:
            usage = {
                "prompt_tokens": getattr(response.usage_metadata, "prompt_token_count", 0) or 0,
                "completion_tokens": getattr(response.usage_metadata, "candidates_token_count", 0) or 0,
                "total_tokens": getattr(response.usage_metadata, "total_token_count", 0) or 0,
            }

        return LLMResponse(
            text=text,
            model=model,
            provider="gemini",
            usage=usage,
            raw=response,
        )

    def _stream_gemini(
        self,
        messages: List[Dict[str, str]],
        system: Optional[str],
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
        **kwargs: Any,
    ) -> Iterator[str]:
        try:
            from google.genai import types
        except ImportError as e:
            raise ImportError("google-genai is required for Gemini provider.") from e

        client = self._get_client("gemini", async_mode=False)

        config_params: Dict[str, Any] = {
            "temperature": temperature,
            "max_output_tokens": max_tokens,
        }
        if system:
            config_params["system_instruction"] = system
        if json_mode:
            config_params["response_mime_type"] = "application/json"

        config = types.GenerateContentConfig(**config_params)

        contents: List[Any] = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            gemini_role = "model" if role in ("assistant", "model") else "user"
            contents.append(types.Content(role=gemini_role, parts=[types.Part.from_text(text=content)]))

        if not contents:
            contents = [types.Content(role="user", parts=[types.Part.from_text(text="")])]

        stream = client.models.generate_content_stream(
            model=model,
            contents=contents,
            config=config,
        )
        for chunk in stream:
            if hasattr(chunk, "text") and chunk.text:
                yield chunk.text

    async def _acall_gemini(
        self,
        messages: List[Dict[str, str]],
        system: Optional[str],
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
        **kwargs: Any,
    ) -> LLMResponse:
        try:
            from google.genai import types
        except ImportError as e:
            raise ImportError("google-genai is required for Gemini provider.") from e

        client = self._get_client("gemini", async_mode=False)

        config_params: Dict[str, Any] = {
            "temperature": temperature,
            "max_output_tokens": max_tokens,
        }
        if system:
            config_params["system_instruction"] = system
        if json_mode:
            config_params["response_mime_type"] = "application/json"

        config = types.GenerateContentConfig(**config_params)

        contents: List[Any] = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            gemini_role = "model" if role in ("assistant", "model") else "user"
            contents.append(types.Content(role=gemini_role, parts=[types.Part.from_text(text=content)]))

        if not contents:
            contents = [types.Content(role="user", parts=[types.Part.from_text(text="")])]

        if hasattr(client, "aio") and hasattr(client.aio, "models"):
            response = await client.aio.models.generate_content(
                model=model,
                contents=contents,
                config=config,
            )
        else:
            response = await asyncio.to_thread(
                client.models.generate_content,
                model=model,
                contents=contents,
                config=config,
            )

        text = response.text or ""
        usage: Dict[str, Any] = {}
        if hasattr(response, "usage_metadata") and response.usage_metadata:
            usage = {
                "prompt_tokens": getattr(response.usage_metadata, "prompt_token_count", 0) or 0,
                "completion_tokens": getattr(response.usage_metadata, "candidates_token_count", 0) or 0,
                "total_tokens": getattr(response.usage_metadata, "total_token_count", 0) or 0,
            }

        return LLMResponse(
            text=text,
            model=model,
            provider="gemini",
            usage=usage,
            raw=response,
        )

    # -------------------------------------------------------------------------
    # Provider Implementations - OpenAI (openai)
    # -------------------------------------------------------------------------

    def _call_openai(
        self,
        messages: List[Dict[str, str]],
        system: Optional[str],
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
        **kwargs: Any,
    ) -> LLMResponse:
        client = self._get_client("openai", async_mode=False)

        formatted_msgs: List[Dict[str, str]] = []
        if system:
            formatted_msgs.append({"role": "system", "content": system})
        formatted_msgs.extend(messages)

        create_kwargs: Dict[str, Any] = {
            "model": model,
            "messages": formatted_msgs,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            create_kwargs["response_format"] = {"type": "json_object"}
        create_kwargs.update(kwargs)

        response = client.chat.completions.create(**create_kwargs)

        text = response.choices[0].message.content or ""
        usage: Dict[str, Any] = {}
        if hasattr(response, "usage") and response.usage:
            usage = {
                "prompt_tokens": getattr(response.usage, "prompt_tokens", 0) or 0,
                "completion_tokens": getattr(response.usage, "completion_tokens", 0) or 0,
                "total_tokens": getattr(response.usage, "total_tokens", 0) or 0,
            }

        return LLMResponse(
            text=text,
            model=model,
            provider="openai",
            usage=usage,
            raw=response,
        )

    def _stream_openai(
        self,
        messages: List[Dict[str, str]],
        system: Optional[str],
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
        **kwargs: Any,
    ) -> Iterator[str]:
        client = self._get_client("openai", async_mode=False)

        formatted_msgs: List[Dict[str, str]] = []
        if system:
            formatted_msgs.append({"role": "system", "content": system})
        formatted_msgs.extend(messages)

        create_kwargs: Dict[str, Any] = {
            "model": model,
            "messages": formatted_msgs,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }
        if json_mode:
            create_kwargs["response_format"] = {"type": "json_object"}
        create_kwargs.update(kwargs)

        stream = client.chat.completions.create(**create_kwargs)
        for chunk in stream:
            if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content

    async def _acall_openai(
        self,
        messages: List[Dict[str, str]],
        system: Optional[str],
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
        **kwargs: Any,
    ) -> LLMResponse:
        aclient = self._get_client("openai", async_mode=True)

        formatted_msgs: List[Dict[str, str]] = []
        if system:
            formatted_msgs.append({"role": "system", "content": system})
        formatted_msgs.extend(messages)

        create_kwargs: Dict[str, Any] = {
            "model": model,
            "messages": formatted_msgs,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            create_kwargs["response_format"] = {"type": "json_object"}
        create_kwargs.update(kwargs)

        response = await aclient.chat.completions.create(**create_kwargs)

        text = response.choices[0].message.content or ""
        usage: Dict[str, Any] = {}
        if hasattr(response, "usage") and response.usage:
            usage = {
                "prompt_tokens": getattr(response.usage, "prompt_tokens", 0) or 0,
                "completion_tokens": getattr(response.usage, "completion_tokens", 0) or 0,
                "total_tokens": getattr(response.usage, "total_tokens", 0) or 0,
            }

        return LLMResponse(
            text=text,
            model=model,
            provider="openai",
            usage=usage,
            raw=response,
        )

    # -------------------------------------------------------------------------
    # Provider Implementations - Anthropic (anthropic)
    # -------------------------------------------------------------------------

    def _call_anthropic(
        self,
        messages: List[Dict[str, str]],
        system: Optional[str],
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
        **kwargs: Any,
    ) -> LLMResponse:
        client = self._get_client("anthropic", async_mode=False)

        anthropic_msgs: List[Dict[str, str]] = []
        for m in messages:
            role = "assistant" if m.get("role") in ("assistant", "model") else "user"
            anthropic_msgs.append({"role": role, "content": m.get("content", "")})

        if not anthropic_msgs:
            anthropic_msgs.append({"role": "user", "content": ""})

        eff_system = system or ""
        if json_mode:
            json_instruction = (
                "You must respond with valid JSON only. "
                "Do not include explanation or markdown code fences outside the JSON."
            )
            eff_system = f"{eff_system}\n\n{json_instruction}".strip()

        create_kwargs: Dict[str, Any] = {
            "model": model,
            "messages": anthropic_msgs,
            "max_tokens": max_tokens or 4096,
            "temperature": temperature,
        }
        if eff_system:
            create_kwargs["system"] = eff_system
        create_kwargs.update(kwargs)

        response = client.messages.create(**create_kwargs)

        text = "".join(b.text for b in response.content if hasattr(b, "text"))
        usage: Dict[str, Any] = {}
        if hasattr(response, "usage") and response.usage:
            prompt_tokens = getattr(response.usage, "input_tokens", 0) or 0
            completion_tokens = getattr(response.usage, "output_tokens", 0) or 0
            usage = {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens,
            }

        return LLMResponse(
            text=text,
            model=model,
            provider="anthropic",
            usage=usage,
            raw=response,
        )

    def _stream_anthropic(
        self,
        messages: List[Dict[str, str]],
        system: Optional[str],
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
        **kwargs: Any,
    ) -> Iterator[str]:
        client = self._get_client("anthropic", async_mode=False)

        anthropic_msgs: List[Dict[str, str]] = []
        for m in messages:
            role = "assistant" if m.get("role") in ("assistant", "model") else "user"
            anthropic_msgs.append({"role": role, "content": m.get("content", "")})

        if not anthropic_msgs:
            anthropic_msgs.append({"role": "user", "content": ""})

        eff_system = system or ""
        if json_mode:
            eff_system = f"{eff_system}\n\nYou must respond with valid JSON only.".strip()

        create_kwargs: Dict[str, Any] = {
            "model": model,
            "messages": anthropic_msgs,
            "max_tokens": max_tokens or 4096,
            "temperature": temperature,
        }
        if eff_system:
            create_kwargs["system"] = eff_system
        create_kwargs.update(kwargs)

        with client.messages.stream(**create_kwargs) as stream:
            for text_chunk in stream.text_stream:
                yield text_chunk

    async def _acall_anthropic(
        self,
        messages: List[Dict[str, str]],
        system: Optional[str],
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
        **kwargs: Any,
    ) -> LLMResponse:
        aclient = self._get_client("anthropic", async_mode=True)

        anthropic_msgs: List[Dict[str, str]] = []
        for m in messages:
            role = "assistant" if m.get("role") in ("assistant", "model") else "user"
            anthropic_msgs.append({"role": role, "content": m.get("content", "")})

        if not anthropic_msgs:
            anthropic_msgs.append({"role": "user", "content": ""})

        eff_system = system or ""
        if json_mode:
            eff_system = f"{eff_system}\n\nYou must respond with valid JSON only.".strip()

        create_kwargs: Dict[str, Any] = {
            "model": model,
            "messages": anthropic_msgs,
            "max_tokens": max_tokens or 4096,
            "temperature": temperature,
        }
        if eff_system:
            create_kwargs["system"] = eff_system
        create_kwargs.update(kwargs)

        response = await aclient.messages.create(**create_kwargs)

        text = "".join(b.text for b in response.content if hasattr(b, "text"))
        usage: Dict[str, Any] = {}
        if hasattr(response, "usage") and response.usage:
            prompt_tokens = getattr(response.usage, "input_tokens", 0) or 0
            completion_tokens = getattr(response.usage, "output_tokens", 0) or 0
            usage = {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens,
            }

        return LLMResponse(
            text=text,
            model=model,
            provider="anthropic",
            usage=usage,
            raw=response,
        )

    # -------------------------------------------------------------------------
    # Provider Implementations - Groq (groq)
    # -------------------------------------------------------------------------

    def _call_groq(
        self,
        messages: List[Dict[str, str]],
        system: Optional[str],
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
        **kwargs: Any,
    ) -> LLMResponse:
        client = self._get_client("groq", async_mode=False)

        formatted_msgs: List[Dict[str, str]] = []
        if system:
            formatted_msgs.append({"role": "system", "content": system})
        formatted_msgs.extend(messages)

        create_kwargs: Dict[str, Any] = {
            "model": model,
            "messages": formatted_msgs,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            create_kwargs["response_format"] = {"type": "json_object"}
        create_kwargs.update(kwargs)

        response = client.chat.completions.create(**create_kwargs)

        text = response.choices[0].message.content or ""
        usage: Dict[str, Any] = {}
        if hasattr(response, "usage") and response.usage:
            usage = {
                "prompt_tokens": getattr(response.usage, "prompt_tokens", 0) or 0,
                "completion_tokens": getattr(response.usage, "completion_tokens", 0) or 0,
                "total_tokens": getattr(response.usage, "total_tokens", 0) or 0,
            }

        return LLMResponse(
            text=text,
            model=model,
            provider="groq",
            usage=usage,
            raw=response,
        )

    def _stream_groq(
        self,
        messages: List[Dict[str, str]],
        system: Optional[str],
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
        **kwargs: Any,
    ) -> Iterator[str]:
        client = self._get_client("groq", async_mode=False)

        formatted_msgs: List[Dict[str, str]] = []
        if system:
            formatted_msgs.append({"role": "system", "content": system})
        formatted_msgs.extend(messages)

        create_kwargs: Dict[str, Any] = {
            "model": model,
            "messages": formatted_msgs,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }
        if json_mode:
            create_kwargs["response_format"] = {"type": "json_object"}
        create_kwargs.update(kwargs)

        stream = client.chat.completions.create(**create_kwargs)
        for chunk in stream:
            if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content

    async def _acall_groq(
        self,
        messages: List[Dict[str, str]],
        system: Optional[str],
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
        **kwargs: Any,
    ) -> LLMResponse:
        aclient = self._get_client("groq", async_mode=True)

        formatted_msgs: List[Dict[str, str]] = []
        if system:
            formatted_msgs.append({"role": "system", "content": system})
        formatted_msgs.extend(messages)

        create_kwargs: Dict[str, Any] = {
            "model": model,
            "messages": formatted_msgs,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            create_kwargs["response_format"] = {"type": "json_object"}
        create_kwargs.update(kwargs)

        response = await aclient.chat.completions.create(**create_kwargs)

        text = response.choices[0].message.content or ""
        usage: Dict[str, Any] = {}
        if hasattr(response, "usage") and response.usage:
            usage = {
                "prompt_tokens": getattr(response.usage, "prompt_tokens", 0) or 0,
                "completion_tokens": getattr(response.usage, "completion_tokens", 0) or 0,
                "total_tokens": getattr(response.usage, "total_tokens", 0) or 0,
            }

        return LLMResponse(
            text=text,
            model=model,
            provider="groq",
            usage=usage,
            raw=response,
        )

    # -------------------------------------------------------------------------
    # Provider Implementations - Ollama (requests)
    # -------------------------------------------------------------------------

    def _call_ollama(
        self,
        messages: List[Dict[str, str]],
        system: Optional[str],
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
        **kwargs: Any,
    ) -> LLMResponse:
        session = self._get_client("ollama", async_mode=False)

        base_url = (
            os.getenv("OLLAMA_HOST")
            or os.getenv("OLLAMA_BASE_URL")
            or "http://localhost:11434"
        ).rstrip("/")

        formatted_msgs: List[Dict[str, str]] = []
        if system:
            formatted_msgs.append({"role": "system", "content": system})
        formatted_msgs.extend(messages)

        payload: Dict[str, Any] = {
            "model": model,
            "messages": formatted_msgs,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }
        if json_mode:
            payload["format"] = "json"

        timeout = kwargs.get("timeout", 120.0)
        resp = session.post(f"{base_url}/api/chat", json=payload, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()

        text = data.get("message", {}).get("content", "")
        prompt_tokens = data.get("prompt_eval_count", 0) or 0
        completion_tokens = data.get("eval_count", 0) or 0
        usage = {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
        }

        return LLMResponse(
            text=text,
            model=model,
            provider="ollama",
            usage=usage,
            raw=data,
        )

    def _stream_ollama(
        self,
        messages: List[Dict[str, str]],
        system: Optional[str],
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
        **kwargs: Any,
    ) -> Iterator[str]:
        session = self._get_client("ollama", async_mode=False)

        base_url = (
            os.getenv("OLLAMA_HOST")
            or os.getenv("OLLAMA_BASE_URL")
            or "http://localhost:11434"
        ).rstrip("/")

        formatted_msgs: List[Dict[str, str]] = []
        if system:
            formatted_msgs.append({"role": "system", "content": system})
        formatted_msgs.extend(messages)

        payload: Dict[str, Any] = {
            "model": model,
            "messages": formatted_msgs,
            "stream": True,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }
        if json_mode:
            payload["format"] = "json"

        timeout = kwargs.get("timeout", 120.0)
        resp = session.post(f"{base_url}/api/chat", json=payload, stream=True, timeout=timeout)
        resp.raise_for_status()

        for line in resp.iter_lines():
            if line:
                line_str = line.decode("utf-8") if isinstance(line, bytes) else line
                try:
                    chunk = json.loads(line_str)
                    content = chunk.get("message", {}).get("content", "")
                    if content:
                        yield content
                except json.JSONDecodeError:
                    continue

    async def _acall_ollama(
        self,
        messages: List[Dict[str, str]],
        system: Optional[str],
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
        **kwargs: Any,
    ) -> LLMResponse:
        return await asyncio.to_thread(
            self._call_ollama,
            messages=messages,
            system=system,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=json_mode,
            **kwargs,
        )

    # -------------------------------------------------------------------------
    # Provider Implementations - OpenRouter (requests)
    # -------------------------------------------------------------------------

    def _call_openrouter(
        self,
        messages: List[Dict[str, str]],
        system: Optional[str],
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
        **kwargs: Any,
    ) -> LLMResponse:
        session = self._get_client("openrouter", async_mode=False)

        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            raise ValueError("OPENROUTER_API_KEY environment variable is not set.")

        formatted_msgs: List[Dict[str, str]] = []
        if system:
            formatted_msgs.append({"role": "system", "content": system})
        formatted_msgs.extend(messages)

        payload: Dict[str, Any] = {
            "model": model,
            "messages": formatted_msgs,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": os.getenv("OPENROUTER_REFERRER", "https://shortvideostudio.local"),
            "X-Title": os.getenv("OPENROUTER_TITLE", "ShortVideoStudio"),
        }

        timeout = kwargs.get("timeout", 120.0)
        resp = session.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers=headers,
            json=payload,
            timeout=timeout,
        )
        resp.raise_for_status()
        data = resp.json()

        text = ""
        choices = data.get("choices", [])
        if choices:
            text = choices[0].get("message", {}).get("content", "") or ""

        usage_data = data.get("usage", {})
        prompt_tokens = usage_data.get("prompt_tokens", 0) or 0
        completion_tokens = usage_data.get("completion_tokens", 0) or 0
        total_tokens = usage_data.get("total_tokens", prompt_tokens + completion_tokens) or 0
        usage = {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
        }

        return LLMResponse(
            text=text,
            model=model,
            provider="openrouter",
            usage=usage,
            raw=data,
        )

    def _stream_openrouter(
        self,
        messages: List[Dict[str, str]],
        system: Optional[str],
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
        **kwargs: Any,
    ) -> Iterator[str]:
        session = self._get_client("openrouter", async_mode=False)

        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            raise ValueError("OPENROUTER_API_KEY environment variable is not set.")

        formatted_msgs: List[Dict[str, str]] = []
        if system:
            formatted_msgs.append({"role": "system", "content": system})
        formatted_msgs.extend(messages)

        payload: Dict[str, Any] = {
            "model": model,
            "messages": formatted_msgs,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": os.getenv("OPENROUTER_REFERRER", "https://shortvideostudio.local"),
            "X-Title": os.getenv("OPENROUTER_TITLE", "ShortVideoStudio"),
        }

        timeout = kwargs.get("timeout", 120.0)
        resp = session.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers=headers,
            json=payload,
            stream=True,
            timeout=timeout,
        )
        resp.raise_for_status()

        for line in resp.iter_lines():
            if line:
                line_str = line.decode("utf-8") if isinstance(line, bytes) else line
                if line_str.startswith("data: "):
                    data_str = line_str[6:].strip()
                    if data_str == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data_str)
                        choices = chunk.get("choices", [])
                        if choices:
                            delta = choices[0].get("delta", {}).get("content", "")
                            if delta:
                                yield delta
                    except json.JSONDecodeError:
                        continue

    async def _acall_openrouter(
        self,
        messages: List[Dict[str, str]],
        system: Optional[str],
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
        **kwargs: Any,
    ) -> LLMResponse:
        return await asyncio.to_thread(
            self._call_openrouter,
            messages=messages,
            system=system,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=json_mode,
            **kwargs,
        )

    # -------------------------------------------------------------------------
    # Dispatchers
    # -------------------------------------------------------------------------

    def _dispatch_complete(
        self,
        provider: str,
        messages: List[Dict[str, str]],
        system: Optional[str],
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
        **kwargs: Any,
    ) -> LLMResponse:
        """Route synchronous completion request to specific provider implementation."""
        if provider == "gemini":
            return self._call_gemini(messages, system, model, temperature, max_tokens, json_mode, **kwargs)
        elif provider == "openai":
            return self._call_openai(messages, system, model, temperature, max_tokens, json_mode, **kwargs)
        elif provider == "anthropic":
            return self._call_anthropic(messages, system, model, temperature, max_tokens, json_mode, **kwargs)
        elif provider == "groq":
            return self._call_groq(messages, system, model, temperature, max_tokens, json_mode, **kwargs)
        elif provider == "ollama":
            return self._call_ollama(messages, system, model, temperature, max_tokens, json_mode, **kwargs)
        elif provider == "openrouter":
            return self._call_openrouter(messages, system, model, temperature, max_tokens, json_mode, **kwargs)
        else:
            raise ValueError(f"Unknown provider: '{provider}'. Supported: {self.KNOWN_PROVIDERS}")

    async def _dispatch_acomplete(
        self,
        provider: str,
        messages: List[Dict[str, str]],
        system: Optional[str],
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
        **kwargs: Any,
    ) -> LLMResponse:
        """Route asynchronous completion request to specific provider implementation."""
        if provider == "gemini":
            return await self._acall_gemini(messages, system, model, temperature, max_tokens, json_mode, **kwargs)
        elif provider == "openai":
            return await self._acall_openai(messages, system, model, temperature, max_tokens, json_mode, **kwargs)
        elif provider == "anthropic":
            return await self._acall_anthropic(messages, system, model, temperature, max_tokens, json_mode, **kwargs)
        elif provider == "groq":
            return await self._acall_groq(messages, system, model, temperature, max_tokens, json_mode, **kwargs)
        elif provider == "ollama":
            return await self._acall_ollama(messages, system, model, temperature, max_tokens, json_mode, **kwargs)
        elif provider == "openrouter":
            return await self._acall_openrouter(messages, system, model, temperature, max_tokens, json_mode, **kwargs)
        else:
            raise ValueError(f"Unknown provider: '{provider}'. Supported: {self.KNOWN_PROVIDERS}")

    def _dispatch_stream(
        self,
        provider: str,
        messages: List[Dict[str, str]],
        system: Optional[str],
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
        **kwargs: Any,
    ) -> Iterator[str]:
        """Route streaming request to specific provider implementation."""
        if provider == "gemini":
            return self._stream_gemini(messages, system, model, temperature, max_tokens, json_mode, **kwargs)
        elif provider == "openai":
            return self._stream_openai(messages, system, model, temperature, max_tokens, json_mode, **kwargs)
        elif provider == "anthropic":
            return self._stream_anthropic(messages, system, model, temperature, max_tokens, json_mode, **kwargs)
        elif provider == "groq":
            return self._stream_groq(messages, system, model, temperature, max_tokens, json_mode, **kwargs)
        elif provider == "ollama":
            return self._stream_ollama(messages, system, model, temperature, max_tokens, json_mode, **kwargs)
        elif provider == "openrouter":
            return self._stream_openrouter(messages, system, model, temperature, max_tokens, json_mode, **kwargs)
        else:
            raise ValueError(f"Unknown provider: '{provider}'. Supported: {self.KNOWN_PROVIDERS}")

    # -------------------------------------------------------------------------
    # Public API: complete, chat, stream, acomplete, achat, astream
    # -------------------------------------------------------------------------

    def complete(
        self,
        provider: Optional[Union[str, List[Dict[str, str]]]] = "gemini",
        prompt: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        system: Optional[str] = None,
        json_mode: bool = False,
        fallback: bool = True,
        messages: Optional[List[Dict[str, str]]] = None,
        **kwargs: Any,
    ) -> LLMResponse:
        """
        Generate completion across any supported LLM provider.

        Args:
            provider: Target provider ('gemini', 'openai', 'anthropic', 'groq', 'ollama', 'openrouter')
            prompt: Text prompt input
            model: Model name override or None for provider default
            temperature: Sampling temperature (default 0.7)
            max_tokens: Maximum tokens in generated completion (default 4096)
            system: Optional system instruction prompt
            json_mode: When True, enforce JSON output structure
            fallback: When True, cascades to next available provider if primary fails
            messages: Optional multi-turn message history

        Returns:
            LLMResponse with text, model, provider, usage dict, and raw payload
        """
        resolved_provider, resolved_prompt, resolved_messages = self._normalize_call_args(
            provider=provider, prompt=prompt, messages=messages
        )
        formatted_msgs, eff_system = self._prepare_messages(
            prompt=resolved_prompt, messages=resolved_messages, system=system
        )

        providers_to_try = self._get_fallback_chain(resolved_provider) if fallback else [resolved_provider]
        errors: List[Tuple[str, str]] = []

        for p in providers_to_try:
            resolved_model = self._resolve_model(p, model, original_provider=resolved_provider)
            try:
                return self._dispatch_complete(
                    provider=p,
                    messages=formatted_msgs,
                    system=eff_system,
                    model=resolved_model,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    json_mode=json_mode,
                    **kwargs,
                )
            except Exception as exc:
                errors.append((p, str(exc)))
                logger.warning(
                    f"LLM provider '{p}' failed: {exc}. "
                    + (f"Trying fallback..." if p != providers_to_try[-1] else "No further fallbacks.")
                )

        error_summary = "; ".join(f"[{p}]: {err}" for p, err in errors)
        raise RuntimeError(f"All LLM providers failed for complete(): {error_summary}")

    def chat(
        self,
        provider: Optional[Union[str, List[Dict[str, str]]]] = "gemini",
        messages: Optional[List[Dict[str, str]]] = None,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        system: Optional[str] = None,
        json_mode: bool = False,
        fallback: bool = True,
        **kwargs: Any,
    ) -> LLMResponse:
        """
        Multi-turn chat interface.

        Args:
            provider: Target provider name or list of message dictionaries
            messages: List of message dictionaries with 'role' and 'content'
            model: Model name override or None
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            system: Optional system instructions
            json_mode: Whether to enforce JSON output
            fallback: Whether to attempt cascading fallback on failure

        Returns:
            LLMResponse dataclass
        """
        if isinstance(provider, list):
            messages = provider
            provider = self.detect_provider()

        return self.complete(
            provider=provider,
            prompt=None,
            messages=messages,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            system=system,
            json_mode=json_mode,
            fallback=fallback,
            **kwargs,
        )

    def stream(
        self,
        provider: Optional[Union[str, List[Dict[str, str]]]] = "gemini",
        prompt: Optional[str] = None,
        messages: Optional[List[Dict[str, str]]] = None,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        system: Optional[str] = None,
        json_mode: bool = False,
        fallback: bool = True,
        **kwargs: Any,
    ) -> Iterator[str]:
        """
        Stream output tokens/chunks from LLM provider.

        Yields:
            Chunks of generated text
        """
        resolved_provider, resolved_prompt, resolved_messages = self._normalize_call_args(
            provider=provider, prompt=prompt, messages=messages
        )
        formatted_msgs, eff_system = self._prepare_messages(
            prompt=resolved_prompt, messages=resolved_messages, system=system
        )

        providers_to_try = self._get_fallback_chain(resolved_provider) if fallback else [resolved_provider]
        errors: List[Tuple[str, str]] = []

        for p in providers_to_try:
            resolved_model = self._resolve_model(p, model, original_provider=resolved_provider)
            has_yielded = False
            try:
                chunk_iter = self._dispatch_stream(
                    provider=p,
                    messages=formatted_msgs,
                    system=eff_system,
                    model=resolved_model,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    json_mode=json_mode,
                    **kwargs,
                )
                for chunk in chunk_iter:
                    has_yielded = True
                    yield chunk
                return
            except Exception as exc:
                if has_yielded:
                    # Once chunks have been emitted to the caller, cannot silently fallback
                    raise
                errors.append((p, str(exc)))
                logger.warning(
                    f"LLM stream provider '{p}' failed before yielding: {exc}. "
                    + (f"Trying fallback..." if p != providers_to_try[-1] else "No further fallbacks.")
                )

        error_summary = "; ".join(f"[{p}]: {err}" for p, err in errors)
        raise RuntimeError(f"All LLM providers failed for stream(): {error_summary}")

    async def acomplete(
        self,
        provider: Optional[Union[str, List[Dict[str, str]]]] = "gemini",
        prompt: Optional[str] = None,
        messages: Optional[List[Dict[str, str]]] = None,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        system: Optional[str] = None,
        json_mode: bool = False,
        fallback: bool = True,
        **kwargs: Any,
    ) -> LLMResponse:
        """
        Asynchronously generate completion across any supported LLM provider.

        Args:
            provider: Target provider
            prompt: Text prompt input
            messages: Optional multi-turn message history
            model: Model name override or None
            temperature: Sampling temperature
            max_tokens: Maximum tokens in generated completion
            system: Optional system instruction prompt
            json_mode: When True, enforce JSON output structure
            fallback: When True, cascades to next available provider if primary fails

        Returns:
            LLMResponse dataclass
        """
        resolved_provider, resolved_prompt, resolved_messages = self._normalize_call_args(
            provider=provider, prompt=prompt, messages=messages
        )
        formatted_msgs, eff_system = self._prepare_messages(
            prompt=resolved_prompt, messages=resolved_messages, system=system
        )

        providers_to_try = self._get_fallback_chain(resolved_provider) if fallback else [resolved_provider]
        errors: List[Tuple[str, str]] = []

        for p in providers_to_try:
            resolved_model = self._resolve_model(p, model, original_provider=resolved_provider)
            try:
                return await self._dispatch_acomplete(
                    provider=p,
                    messages=formatted_msgs,
                    system=eff_system,
                    model=resolved_model,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    json_mode=json_mode,
                    **kwargs,
                )
            except Exception as exc:
                errors.append((p, str(exc)))
                logger.warning(
                    f"LLM async provider '{p}' failed: {exc}. "
                    + (f"Trying fallback..." if p != providers_to_try[-1] else "No further fallbacks.")
                )

        error_summary = "; ".join(f"[{p}]: {err}" for p, err in errors)
        raise RuntimeError(f"All LLM providers failed for acomplete(): {error_summary}")

    async def achat(
        self,
        provider: Optional[Union[str, List[Dict[str, str]]]] = "gemini",
        messages: Optional[List[Dict[str, str]]] = None,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        system: Optional[str] = None,
        json_mode: bool = False,
        fallback: bool = True,
        **kwargs: Any,
    ) -> LLMResponse:
        """Asynchronously chat with multi-turn messages."""
        if isinstance(provider, list):
            messages = provider
            provider = self.detect_provider()

        return await self.acomplete(
            provider=provider,
            prompt=None,
            messages=messages,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            system=system,
            json_mode=json_mode,
            fallback=fallback,
            **kwargs,
        )

    async def astream(
        self,
        provider: Optional[Union[str, List[Dict[str, str]]]] = "gemini",
        prompt: Optional[str] = None,
        messages: Optional[List[Dict[str, str]]] = None,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        system: Optional[str] = None,
        json_mode: bool = False,
        fallback: bool = True,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        """Asynchronously stream output tokens/chunks from LLM provider."""
        loop = asyncio.get_running_loop()
        sync_iter = self.stream(
            provider=provider,
            prompt=prompt,
            messages=messages,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            system=system,
            json_mode=json_mode,
            fallback=fallback,
            **kwargs,
        )

        def _fetch_next():
            try:
                return next(sync_iter), False
            except StopIteration:
                return None, True

        while True:
            chunk, stopped = await loop.run_in_executor(None, _fetch_next)
            if stopped:
                break
            if chunk is not None:
                yield chunk


# -------------------------------------------------------------------------
# Singleton instance and accessor
# -------------------------------------------------------------------------

llm = LLMRouter()


def get_router() -> LLMRouter:
    """Return the singleton LLMRouter instance."""
    return llm


__all__ = [
    "LLMRouter",
    "LLMResponse",
    "llm",
    "get_router",
]
