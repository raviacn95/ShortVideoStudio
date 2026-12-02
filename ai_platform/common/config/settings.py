"""Configuration and settings management for AI Platform.

Provides Pydantic BaseSettings with environment variable loading,
secure API key management (SecretStr masking, dynamic lookup, validation),
feature flag evaluation, and categorized subsystem settings.
"""

from __future__ import annotations

import os
from enum import Enum
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Optional, Union

from pydantic import BaseModel, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppEnvironment(str, Enum):
    """Application execution environments."""
    DEVELOPMENT = "development"
    TESTING = "testing"
    STAGING = "staging"
    PRODUCTION = "production"


class FeatureFlags(BaseModel):
    """Toggleable feature flags for experimental and operational capabilities."""
    enable_mock_mode: bool = Field(default=False, description="Use mocked responses for external AI APIs")
    enable_cache: bool = Field(default=True, description="Enable caching layer across services")
    enable_gpu_acceleration: bool = Field(default=True, description="Enable CUDA / GPU acceleration where available")
    enable_telemetry: bool = Field(default=False, description="Enable telemetry metrics collection")
    enable_video_preview: bool = Field(default=True, description="Generate low-res quick video previews")
    enable_watermark: bool = Field(default=False, description="Apply watermark to exported videos")
    enable_debug_mode: bool = Field(default=False, description="Enable verbose diagnostic outputs")
    enable_streaming_tts: bool = Field(default=True, description="Enable streaming audio generation for TTS")
    enable_async_processing: bool = Field(default=True, description="Use background async queues for heavy jobs")
    enable_code_grounding: bool = Field(default=True, description="Enable agent code grounding tool")
    custom_flags: Dict[str, bool] = Field(default_factory=dict, description="Custom dynamic boolean feature flags")

    def is_enabled(self, flag_name: str, default: bool = False) -> bool:
        """Check if a standard or custom feature flag is enabled."""
        if hasattr(self, flag_name) and flag_name != "custom_flags":
            val = getattr(self, flag_name)
            if isinstance(val, bool):
                return val
        return self.custom_flags.get(flag_name, default)

    def set_flag(self, flag_name: str, enabled: bool) -> None:
        """Dynamically set or override a feature flag."""
        if hasattr(self, flag_name) and flag_name != "custom_flags":
            setattr(self, flag_name, enabled)
        else:
            self.custom_flags[flag_name] = enabled


class APISettings(BaseModel):
    """API Keys and endpoints for AI model providers and external services."""
    openai_api_key: Optional[SecretStr] = Field(default=None, description="OpenAI API key")
    anthropic_api_key: Optional[SecretStr] = Field(default=None, description="Anthropic Claude API key")
    gemini_api_key: Optional[SecretStr] = Field(default=None, description="Google Gemini API key")
    google_api_key: Optional[SecretStr] = Field(default=None, description="Google Cloud / Vertex API key")
    groq_api_key: Optional[SecretStr] = Field(default=None, description="Groq API key")
    deepseek_api_key: Optional[SecretStr] = Field(default=None, description="DeepSeek API key")
    mistral_api_key: Optional[SecretStr] = Field(default=None, description="Mistral AI API key")
    openrouter_api_key: Optional[SecretStr] = Field(default=None, description="OpenRouter API key")
    elevenlabs_api_key: Optional[SecretStr] = Field(default=None, description="ElevenLabs Voice API key")
    replicate_api_token: Optional[SecretStr] = Field(default=None, description="Replicate API token")
    fal_key: Optional[SecretStr] = Field(default=None, description="Fal.ai API key")
    runway_api_key: Optional[SecretStr] = Field(default=None, description="Runway ML API key")
    pika_api_key: Optional[SecretStr] = Field(default=None, description="Pika API key")
    huggingface_token: Optional[SecretStr] = Field(default=None, description="Hugging Face User Access Token")
    cohere_api_key: Optional[SecretStr] = Field(default=None, description="Cohere API key")
    assemblyai_api_key: Optional[SecretStr] = Field(default=None, description="AssemblyAI API key")
    pexel_api_key: Optional[SecretStr] = Field(default=None, description="Pexels Stock API key")
    pixabay_api_key: Optional[SecretStr] = Field(default=None, description="Pixabay Stock API key")
    
    # Custom / dynamic keys storage
    extra_keys: Dict[str, SecretStr] = Field(default_factory=dict, description="Additional custom API keys")

    model_config = {"arbitrary_types_allowed": True}

    def get_key(self, provider: str, default: Optional[str] = None) -> Optional[str]:
        """
        Retrieve raw API key string for a given provider.
        Searches standard fields, extra_keys, and OS environment.
        """
        normalized = provider.strip().lower().replace("-", "_")
        candidates = [
            normalized,
            f"{normalized}_api_key",
            f"{normalized}_key",
            f"{normalized}_token",
            f"{normalized}_api_token",
        ]
        
        # Check standard fields
        for cand in candidates:
            if hasattr(self, cand):
                val = getattr(self, cand)
                if val is not None and isinstance(val, SecretStr):
                    return val.get_secret_value()
                elif isinstance(val, str) and val:
                    return val

        # Check extra_keys
        for cand in candidates:
            if cand in self.extra_keys:
                return self.extra_keys[cand].get_secret_value()

        # Check environment directly as fallback
        for cand in candidates:
            env_val = os.getenv(cand.upper()) or os.getenv(cand)
            if env_val:
                return env_val

        return default

    def require_key(self, provider: str) -> str:
        """
        Retrieve raw API key or raise ValueError if not configured.
        """
        key = self.get_key(provider)
        if not key:
            raise ValueError(
                f"Missing required API key for provider '{provider}'. "
                f"Please set the corresponding environment variable (e.g., {provider.upper()}_API_KEY) "
                f"or configure it in Settings."
            )
        return key

    def has_key(self, provider: str) -> bool:
        """Check if an API key is configured for a provider."""
        return self.get_key(provider) is not None

    def set_key(self, provider: str, key_value: str) -> None:
        """Dynamically set or override an API key."""
        normalized = provider.strip().lower().replace("-", "_")
        cand = f"{normalized}_api_key" if not normalized.endswith(("_key", "_token")) else normalized
        secret = SecretStr(key_value)
        if hasattr(self, cand):
            setattr(self, cand, secret)
        else:
            self.extra_keys[normalized] = secret

    @staticmethod
    def mask_key(key: Optional[str], visible_chars: int = 4) -> str:
        """Mask a sensitive API key for safe logging (e.g., 'sk-...1234')."""
        if not key:
            return "<none>"
        key_str = key if isinstance(key, str) else str(key)
        if len(key_str) <= visible_chars * 2:
            return "***"
        prefix = key_str[:visible_chars]
        suffix = key_str[-visible_chars:]
        return f"{prefix}...{suffix}"


class StorageSettings(BaseModel):
    """File storage and directory configurations."""
    base_dir: Path = Field(default_factory=lambda: Path(os.getcwd()))
    data_dir: Path = Field(default_factory=lambda: Path(os.getcwd()) / "data")
    output_dir: Path = Field(default_factory=lambda: Path(os.getcwd()) / "output")
    cache_dir: Path = Field(default_factory=lambda: Path(os.getcwd()) / ".cache" / "store")
    logs_dir: Path = Field(default_factory=lambda: Path(os.getcwd()) / "logs")
    temp_dir: Path = Field(default_factory=lambda: Path(os.getcwd()) / "temp")

    def ensure_directories(self) -> None:
        """Create all configured directories if they do not exist."""
        for path in (self.data_dir, self.output_dir, self.cache_dir, self.logs_dir, self.temp_dir):
            path.mkdir(parents=True, exist_ok=True)


class LoggingSettings(BaseModel):
    """Logging subsystem configuration."""
    level: str = Field(default="INFO", description="Log level: DEBUG, INFO, WARNING, ERROR, CRITICAL")
    use_rich: bool = Field(default=True, description="Enable rich console output")
    json_format: bool = Field(default=False, description="Log in structured JSON format")
    log_to_file: bool = Field(default=True, description="Persist logs to file")
    log_file_name: str = Field(default="ai_platform.log", description="Log file name")
    max_bytes: int = Field(default=10 * 1024 * 1024, description="Max log file size before rotation (10MB)")
    backup_count: int = Field(default=5, description="Number of rotated log backups to retain")


class RetrySettings(BaseModel):
    """Default exponential backoff retry configuration."""
    default_max_retries: int = Field(default=3, description="Default maximum retry attempts")
    default_initial_delay: float = Field(default=1.0, description="Initial retry delay in seconds")
    default_max_delay: float = Field(default=60.0, description="Max delay cap in seconds")
    default_backoff_factor: float = Field(default=2.0, description="Exponential multiplier")
    default_jitter: bool = Field(default=True, description="Whether to apply random jitter to delays")


class CacheSettings(BaseModel):
    """Cache storage configuration."""
    default_ttl: int = Field(default=3600, description="Default cache TTL in seconds (1 hour)")
    default_serializer: str = Field(default="json", description="Default serializer: 'json' or 'pickle'")
    max_memory_items: int = Field(default=500, description="Max in-memory LRU cache items")
    auto_cleanup_expired: bool = Field(default=True, description="Auto-purge expired cache files on init")


class Settings(BaseSettings):
    """Root Application Settings for AI Platform."""
    model_config = SettingsConfigDict(
        env_file=(".env", ".env.local"),
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "ShortVideoStudio AI Platform"
    app_version: str = "1.0.0"
    environment: AppEnvironment = Field(default=AppEnvironment.DEVELOPMENT)
    debug: bool = Field(default=False)

    # Subsystems
    api: APISettings = Field(default_factory=APISettings)
    features: FeatureFlags = Field(default_factory=FeatureFlags)
    storage: StorageSettings = Field(default_factory=StorageSettings)
    logging: LoggingSettings = Field(default_factory=LoggingSettings)
    retry: RetrySettings = Field(default_factory=RetrySettings)
    cache: CacheSettings = Field(default_factory=CacheSettings)

    def get_api_key(self, provider: str, default: Optional[str] = None) -> Optional[str]:
        """Convenience accessor for provider API key."""
        return self.api.get_key(provider, default=default)

    def require_api_key(self, provider: str) -> str:
        """Convenience accessor to require provider API key or raise."""
        return self.api.require_key(provider)

    def is_feature_enabled(self, flag_name: str, default: bool = False) -> bool:
        """Convenience accessor to check a feature flag."""
        return self.features.is_enabled(flag_name, default=default)

    def mask_key(self, key: Optional[str]) -> str:
        """Convenience accessor to mask sensitive key."""
        return self.api.mask_key(key)


_settings_instance: Optional[Settings] = None


@lru_cache()
def get_settings() -> Settings:
    """
    Get the global singleton Settings instance.
    Cached with lru_cache for performance.
    """
    global _settings_instance
    if _settings_instance is None:
        _settings_instance = Settings()
    return _settings_instance


def reload_settings() -> Settings:
    """
    Clear cache and reload settings from environment and .env files.
    """
    global _settings_instance
    get_settings.cache_clear()
    _settings_instance = Settings()
    return _settings_instance


# Default shared instance
settings: Settings = get_settings()
