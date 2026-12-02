"""File-based caching system supporting JSON and pickle serialization, TTL expiration,
thread-safe in-memory LRU tier, deterministic hash keys, and sync/async function decorators.
"""

from __future__ import annotations

import base64
import collections
import dataclasses
import datetime
import functools
import hashlib
import inspect
import json
import logging
import os
import pickle
import threading
import time
from enum import Enum
from pathlib import Path
from typing import (
    Any,
    Callable,
    Dict,
    List,
    Optional,
    Tuple,
    TypeVar,
    Union,
    cast,
)

logger = logging.getLogger(__name__)

T = TypeVar("T")
F = TypeVar("F", bound=Callable[..., Any])


class SerializerType(str, Enum):
    """Supported cache serialization formats."""
    JSON = "json"
    PICKLE = "pickle"


class ExtendedJSONEncoder(json.JSONEncoder):
    """JSON Encoder that gracefully handles dates, paths, UUIDs, sets, Pydantic models, and bytes."""
    def default(self, obj: Any) -> Any:
        if isinstance(obj, (datetime.datetime, datetime.date, datetime.time)):
            return {"__iso_datetime__": obj.isoformat()}
        elif isinstance(obj, Path):
            return {"__path__": str(obj)}
        elif isinstance(obj, set):
            return {"__set__": sorted(list(obj), key=str)}
        elif isinstance(obj, Enum):
            return obj.value
        elif isinstance(obj, bytes):
            return {"__bytes_b64__": base64.b64encode(obj).decode("ascii")}
        elif dataclasses.is_dataclass(obj) and not isinstance(obj, type):
            return dataclasses.asdict(obj)
        elif hasattr(obj, "model_dump") and callable(obj.model_dump):
            return obj.model_dump(mode="json")
        elif hasattr(obj, "dict") and callable(obj.dict):
            return obj.dict()
        elif hasattr(obj, "__dict__"):
            return {k: v for k, v in obj.__dict__.items() if not k.startswith("_")}
        return super().default(obj)


def json_object_hook(d: Dict[str, Any]) -> Any:
    """Decode custom serialized structures back into Python primitives."""
    if "__iso_datetime__" in d and len(d) == 1:
        try:
            return datetime.datetime.fromisoformat(d["__iso_datetime__"])
        except Exception:
            return d["__iso_datetime__"]
    elif "__path__" in d and len(d) == 1:
        return Path(d["__path__"])
    elif "__set__" in d and len(d) == 1:
        return set(d["__set__"])
    elif "__bytes_b64__" in d and len(d) == 1:
        return base64.b64decode(d["__bytes_b64__"].encode("ascii"))
    return d


def normalize_argument_value(val: Any) -> Any:
    """Normalize any Python argument into a deterministic, JSON-serializable structure."""
    if isinstance(val, (int, float, str, bool, type(None))):
        return val
    elif isinstance(val, (datetime.datetime, datetime.date, datetime.time)):
        return val.isoformat()
    elif isinstance(val, Path):
        return str(val.resolve())
    elif isinstance(val, Enum):
        return val.value
    elif isinstance(val, (list, tuple)):
        return [normalize_argument_value(item) for item in val]
    elif isinstance(val, set):
        normalized = [normalize_argument_value(item) for item in val]
        return sorted(normalized, key=str)
    elif isinstance(val, dict):
        return {
            str(k): normalize_argument_value(v)
            for k, v in sorted(val.items(), key=lambda pair: str(pair[0]))
        }
    elif isinstance(val, bytes):
        return hashlib.sha256(val).hexdigest()
    elif dataclasses.is_dataclass(val) and not isinstance(val, type):
        return normalize_argument_value(dataclasses.asdict(val))
    elif hasattr(val, "model_dump") and callable(val.model_dump):
        return normalize_argument_value(val.model_dump())
    elif hasattr(val, "dict") and callable(val.dict):
        return normalize_argument_value(val.dict())
    return str(val)


def generate_cache_key(
    *args: Any,
    prefix: str = "",
    namespace: str = "",
    **kwargs: Any,
) -> str:
    """
    Generate a deterministic SHA256 cache key based on inputs and namespace.
    
    Args:
        *args: Positional function arguments or arbitrary inputs.
        prefix: Optional human-readable prefix prepended to the hash.
        namespace: Logical namespace grouping.
        **kwargs: Keyword function arguments.
        
    Returns:
        Hexadecimal hash string, optionally prefixed.
    """
    normalized_data = {
        "ns": namespace,
        "args": [normalize_argument_value(a) for a in args],
        "kwargs": {
            k: normalize_argument_value(v)
            for k, v in sorted(kwargs.items(), key=lambda pair: pair[0])
        },
    }
    raw_json = json.dumps(normalized_data, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    digest = hashlib.sha256(raw_json.encode("utf-8")).hexdigest()
    
    if prefix:
        clean_prefix = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in prefix)
        return f"{clean_prefix}_{digest}"
    return digest


class LRUMemoryCache:
    """Thread-safe in-memory LRU cache tier."""
    def __init__(self, max_size: int = 256):
        self.max_size = max(1, max_size)
        self._cache: collections.OrderedDict[str, Tuple[Any, Optional[float]]] = collections.OrderedDict()
        self._lock = threading.RLock()

    def get(self, key: str) -> Tuple[bool, Any]:
        """Get item and update access order. Returns (found, value)."""
        with self._lock:
            if key not in self._cache:
                return False, None
            val, expires_at = self._cache[key]
            if expires_at is not None and time.time() > expires_at:
                del self._cache[key]
                return False, None
            self._cache.move_to_end(key)
            return True, val

    def set(self, key: str, value: Any, ttl: Optional[float] = None) -> None:
        """Insert or update item with optional TTL in seconds."""
        expires_at = (time.time() + ttl) if ttl is not None and ttl > 0 else None
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
            self._cache[key] = (value, expires_at)
            while len(self._cache) > self.max_size:
                self._cache.popitem(last=False)

    def delete(self, key: str) -> bool:
        """Remove key from memory cache."""
        with self._lock:
            if key in self._cache:
                del self._cache[key]
                return True
            return False

    def clear(self) -> None:
        """Flush in-memory cache."""
        with self._lock:
            self._cache.clear()


class FileCacheStore:
    """
    Two-tier (In-Memory LRU + Persistent File-based) cache store.
    Supports JSON and pickle serialization, TTL expiration, namespaces, and atomic writes.
    """
    def __init__(
        self,
        cache_dir: Optional[Union[str, Path]] = None,
        default_ttl: Optional[int] = 3600,
        default_serializer: Union[str, SerializerType] = SerializerType.JSON,
        max_memory_items: int = 256,
    ):
        if cache_dir is not None:
            self.base_dir = Path(cache_dir).resolve()
        else:
            self.base_dir = Path(os.getcwd()) / ".cache" / "store"

        self.default_ttl = default_ttl
        self.default_serializer = (
            SerializerType(default_serializer)
            if isinstance(default_serializer, str)
            else default_serializer
        )
        self.memory_tier = LRUMemoryCache(max_size=max_memory_items)
        self._lock = threading.RLock()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _get_namespace_dir(self, namespace: str) -> Path:
        """Resolve and ensure the directory for a specific namespace."""
        safe_ns = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in namespace) or "default"
        ns_dir = self.base_dir / safe_ns
        ns_dir.mkdir(parents=True, exist_ok=True)
        return ns_dir

    def _get_file_path(self, key: str, namespace: str, serializer: SerializerType) -> Path:
        """Generate full cache filepath for a key."""
        ns_dir = self._get_namespace_dir(namespace)
        ext = ".json" if serializer == SerializerType.JSON else ".pkl"
        safe_key = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in key)
        return ns_dir / f"{safe_key}{ext}"

    def get(self, key: str, default: Any = None, namespace: str = "default") -> Any:
        """
        Retrieve item from cache (checking in-memory LRU first, then disk).
        Returns `default` if missing or expired.
        """
        mem_key = f"{namespace}:{key}"
        found, mem_val = self.memory_tier.get(mem_key)
        if found:
            return mem_val

        # Search disk in namespace directory
        ns_dir = self._get_namespace_dir(namespace)
        safe_key = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in key)
        candidates = [
            (ns_dir / f"{safe_key}.json", SerializerType.JSON),
            (ns_dir / f"{safe_key}.pkl", SerializerType.PICKLE),
        ]

        target_file = None
        target_serializer = None
        for path, s_type in candidates:
            if path.is_file():
                target_file = path
                target_serializer = s_type
                break

        if target_file is None:
            return default

        try:
            with open(target_file, "rb") as f:
                raw_bytes = f.read()

            if target_serializer == SerializerType.JSON:
                envelope = json.loads(raw_bytes.decode("utf-8"), object_hook=json_object_hook)
            else:
                envelope = pickle.loads(raw_bytes)

            meta = envelope.get("metadata", {})
            expires_at = meta.get("expires_at")
            if expires_at is not None and time.time() > float(expires_at):
                # Expired: delete stale file
                try:
                    target_file.unlink(missing_ok=True)
                except OSError:
                    pass
                return default

            data = envelope.get("data")
            # Populate in-memory tier
            ttl_remaining = (float(expires_at) - time.time()) if expires_at is not None else None
            self.memory_tier.set(mem_key, data, ttl=ttl_remaining)

            # Update access metadata in background or fire-and-forget
            meta["access_count"] = meta.get("access_count", 0) + 1
            meta["last_accessed_at"] = time.time()
            return data

        except Exception as read_err:
            logger.warning("Failed to read cache file %s: %s", target_file, read_err)
            return default

    def set(
        self,
        key: str,
        value: Any,
        ttl: Optional[Union[int, float, datetime.timedelta]] = None,
        namespace: str = "default",
        serializer: Optional[Union[str, SerializerType]] = None,
        tags: Optional[List[str]] = None,
    ) -> bool:
        """
        Store item in cache with atomic file persistence and in-memory LRU promotion.
        """
        if serializer is None:
            s_type = self.default_serializer
        elif isinstance(serializer, str):
            s_type = SerializerType(serializer.lower())
        else:
            s_type = serializer

        ttl_seconds: Optional[float] = None
        if isinstance(ttl, datetime.timedelta):
            ttl_seconds = ttl.total_seconds()
        elif ttl is not None:
            ttl_seconds = float(ttl)
        elif self.default_ttl is not None:
            ttl_seconds = float(self.default_ttl)

        now = time.time()
        expires_at = (now + ttl_seconds) if ttl_seconds is not None and ttl_seconds > 0 else None

        envelope = {
            "metadata": {
                "key": key,
                "namespace": namespace,
                "serializer": s_type.value,
                "created_at": now,
                "ttl": ttl_seconds,
                "expires_at": expires_at,
                "last_accessed_at": now,
                "access_count": 0,
                "tags": tags or [],
            },
            "data": value,
        }

        # Update memory tier
        mem_key = f"{namespace}:{key}"
        self.memory_tier.set(mem_key, value, ttl=ttl_seconds)

        # Atomic write to disk
        target_path = self._get_file_path(key, namespace, s_type)
        temp_path = target_path.with_suffix(f"{target_path.suffix}.{os.getpid()}_{time.time_ns()}.tmp")

        try:
            if s_type == SerializerType.JSON:
                encoded = json.dumps(
                    envelope,
                    cls=ExtendedJSONEncoder,
                    ensure_ascii=False,
                    indent=2,
                ).encode("utf-8")
            else:
                encoded = pickle.dumps(envelope, protocol=pickle.HIGHEST_PROTOCOL)

            with open(temp_path, "wb") as f:
                f.write(encoded)
                f.flush()
                os.fsync(f.fileno())

            # Atomic replace
            os.replace(temp_path, target_path)
            return True

        except Exception as write_err:
            logger.warning("Failed to write cache for key '%s': %s", key, write_err)
            if temp_path.exists():
                try:
                    temp_path.unlink()
                except OSError:
                    pass
            return False

    def delete(self, key: str, namespace: str = "default") -> bool:
        """Remove an item from memory and disk cache."""
        mem_key = f"{namespace}:{key}"
        self.memory_tier.delete(mem_key)

        ns_dir = self._get_namespace_dir(namespace)
        safe_key = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in key)
        deleted = False

        for ext in (".json", ".pkl"):
            p = ns_dir / f"{safe_key}{ext}"
            if p.is_file():
                try:
                    p.unlink()
                    deleted = True
                except OSError as err:
                    logger.warning("Failed to delete cache file %s: %s", p, err)

        return deleted

    def exists(self, key: str, namespace: str = "default") -> bool:
        """Check if a valid, unexpired entry exists."""
        return self.get(key, default=_SENTINEL, namespace=namespace) is not _SENTINEL

    def clear(self, namespace: Optional[str] = None) -> int:
        """
        Delete all cached files in a namespace, or across all namespaces if None.
        Returns total number of files deleted.
        """
        self.memory_tier.clear()
        count = 0
        target_dirs = [self._get_namespace_dir(namespace)] if namespace else [
            d for d in self.base_dir.iterdir() if d.is_dir()
        ]

        for d in target_dirs:
            for f in d.glob("*.*"):
                if f.suffix in (".json", ".pkl"):
                    try:
                        f.unlink()
                        count += 1
                    except OSError:
                        pass
        return count

    def cleanup_expired(self, namespace: Optional[str] = None) -> int:
        """
        Purge all expired cache files on disk.
        Returns number of expired entries removed.
        """
        removed = 0
        now = time.time()
        target_dirs = [self._get_namespace_dir(namespace)] if namespace else [
            d for d in self.base_dir.iterdir() if d.is_dir()
        ]

        for d in target_dirs:
            for f in d.glob("*.*"):
                if f.suffix not in (".json", ".pkl"):
                    continue
                try:
                    with open(f, "rb") as fp:
                        raw = fp.read()
                    if f.suffix == ".json":
                        envelope = json.loads(raw.decode("utf-8"), object_hook=json_object_hook)
                    else:
                        envelope = pickle.loads(raw)

                    meta = envelope.get("metadata", {})
                    exp = meta.get("expires_at")
                    if exp is not None and now > float(exp):
                        f.unlink(missing_ok=True)
                        removed += 1
                except Exception:
                    pass
        return removed

    def get_metadata(self, key: str, namespace: str = "default") -> Optional[Dict[str, Any]]:
        """Retrieve stored metadata dictionary without altering access counts."""
        ns_dir = self._get_namespace_dir(namespace)
        safe_key = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in key)
        for ext in (".json", ".pkl"):
            path = ns_dir / f"{safe_key}{ext}"
            if path.is_file():
                try:
                    with open(path, "rb") as f:
                        raw = f.read()
                    if ext == ".json":
                        envelope = json.loads(raw.decode("utf-8"))
                    else:
                        envelope = pickle.loads(raw)
                    return envelope.get("metadata")
                except Exception:
                    return None
        return None

    def invalidate_by_tag(self, tag: str, namespace: Optional[str] = None) -> int:
        """Purge all entries matching a specific tag."""
        invalidated = 0
        target_dirs = [self._get_namespace_dir(namespace)] if namespace else [
            d for d in self.base_dir.iterdir() if d.is_dir()
        ]

        for d in target_dirs:
            for f in d.glob("*.*"):
                if f.suffix not in (".json", ".pkl"):
                    continue
                try:
                    with open(f, "rb") as fp:
                        raw = fp.read()
                    if f.suffix == ".json":
                        envelope = json.loads(raw.decode("utf-8"))
                    else:
                        envelope = pickle.loads(raw)
                    meta = envelope.get("metadata", {})
                    tags = meta.get("tags", [])
                    if tag in tags:
                        f.unlink(missing_ok=True)
                        self.memory_tier.delete(f"{meta.get('namespace', 'default')}:{meta.get('key')}")
                        invalidated += 1
                except Exception:
                    pass
        return invalidated


_SENTINEL = object()
_default_store: Optional[FileCacheStore] = None


def get_default_cache_store() -> FileCacheStore:
    """Get or initialize the global singleton FileCacheStore."""
    global _default_store
    if _default_store is None:
        _default_store = FileCacheStore()
    return _default_store


def cached(
    ttl: Optional[Union[int, float, datetime.timedelta]] = 3600,
    namespace: str = "function_cache",
    serializer: Union[str, SerializerType] = SerializerType.JSON,
    store: Optional[FileCacheStore] = None,
    key_builder: Optional[Callable[..., str]] = None,
    tags: Optional[List[str]] = None,
) -> Callable[[F], F]:
    """
    Decorator to cache function results using the FileCacheStore.
    Seamlessly supports BOTH synchronous and asynchronous functions.
    
    Provides utility methods on the decorated function:
        `fn.cache_clear()` - clear the function's namespace
        `fn.cache_invalidate(*args, **kwargs)` - invalidate specific call result
        `fn.cache_key(*args, **kwargs)` - obtain the cache key
        `fn.cache_store` - reference to the underlying FileCacheStore
    """
    cache_backend = store or get_default_cache_store()

    def decorator(fn: F) -> F:
        fn_name = fn.__name__
        effective_ns = f"{namespace}_{fn_name}" if namespace == "function_cache" else namespace

        def compute_key(*args: Any, **kwargs: Any) -> str:
            if key_builder is not None:
                return key_builder(*args, **kwargs)
            return generate_cache_key(*args, prefix=fn_name, namespace=effective_ns, **kwargs)

        if inspect.iscoroutinefunction(fn):
            @functools.wraps(fn)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                k = compute_key(*args, **kwargs)
                cached_res = cache_backend.get(k, default=_SENTINEL, namespace=effective_ns)
                if cached_res is not _SENTINEL:
                    return cached_res

                result = await fn(*args, **kwargs)
                cache_backend.set(
                    key=k,
                    value=result,
                    ttl=ttl,
                    namespace=effective_ns,
                    serializer=serializer,
                    tags=tags,
                )
                return result

            wrapper = async_wrapper
        else:
            @functools.wraps(fn)
            def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
                k = compute_key(*args, **kwargs)
                cached_res = cache_backend.get(k, default=_SENTINEL, namespace=effective_ns)
                if cached_res is not _SENTINEL:
                    return cached_res

                result = fn(*args, **kwargs)
                cache_backend.set(
                    key=k,
                    value=result,
                    ttl=ttl,
                    namespace=effective_ns,
                    serializer=serializer,
                    tags=tags,
                )
                return result

            wrapper = sync_wrapper

        # Attach management hooks
        setattr(wrapper, "cache_clear", lambda: cache_backend.clear(namespace=effective_ns))
        setattr(wrapper, "cache_invalidate", lambda *a, **kw: cache_backend.delete(compute_key(*a, **kw), namespace=effective_ns))
        setattr(wrapper, "cache_key", compute_key)
        setattr(wrapper, "cache_store", cache_backend)

        return cast(F, wrapper)

    return decorator


# Convenience aliases
cache = cached
lru_cache_disk = cached
