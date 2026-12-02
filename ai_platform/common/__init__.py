"""AI Platform Common Layer.

Provides unified settings, resilient retry backoff, file-based caching,
structured logging with Rich support, and core utilities.
"""

from ai_platform.common.config.settings import (
    AppEnvironment,
    Settings,
    get_settings,
    reload_settings,
    settings,
)
from ai_platform.common.retry.backoff import (
    JitterStrategy,
    MaxRetriesExceededError,
    RetryState,
    async_retry,
    retry,
    sync_retry,
)
from ai_platform.common.cache.store import (
    FileCacheStore,
    cache,
    cached,
    generate_cache_key,
    get_default_cache_store,
)
from ai_platform.common.logging.logger import (
    ContextualLogger,
    StructuredJSONFormatter,
    Timer,
    configure_logging,
    get_logger,
    timed,
)
from ai_platform.common.utils.helpers import (
    compute_file_hash,
    ensure_dir,
    find_files,
    format_bytes,
    get_disk_space,
    read_json,
    read_yaml,
    safe_download,
    safe_download_async,
    safe_filename,
    sanitize_path,
    sha256_file,
    slugify,
    temp_directory,
    temp_file,
    write_json,
    write_yaml,
)

__all__ = [
    # Config
    "AppEnvironment",
    "Settings",
    "get_settings",
    "reload_settings",
    "settings",
    # Retry
    "JitterStrategy",
    "MaxRetriesExceededError",
    "RetryState",
    "async_retry",
    "retry",
    "sync_retry",
    # Cache
    "FileCacheStore",
    "cache",
    "cached",
    "generate_cache_key",
    "get_default_cache_store",
    # Logging
    "ContextualLogger",
    "StructuredJSONFormatter",
    "Timer",
    "configure_logging",
    "get_logger",
    "timed",
    # Utils
    "compute_file_hash",
    "ensure_dir",
    "find_files",
    "format_bytes",
    "get_disk_space",
    "read_json",
    "read_yaml",
    "safe_download",
    "safe_download_async",
    "safe_filename",
    "sanitize_path",
    "sha256_file",
    "slugify",
    "temp_directory",
    "temp_file",
    "write_json",
    "write_yaml",
]
