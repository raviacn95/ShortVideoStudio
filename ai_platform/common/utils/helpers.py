"""Core utilities and helpers for AI Platform.

Provides slug generation, safe filenames, streaming file hashing,
safe atomic file downloads (sync + async), temporary directories/files context managers,
atomic JSON/YAML I/O, and secure filesystem path utilities.
"""

from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import datetime
import hashlib
import json
import logging
import os
import re
import shutil
import tempfile
import time
import unicodedata
from enum import Enum
from pathlib import Path
from typing import (
    Any,
    Dict,
    Generator,
    List,
    Optional,
    Set,
    Tuple,
    Union,
)

import urllib.error
import urllib.request

try:
    import httpx
    HTTPX_AVAILABLE = True
except ImportError:
    HTTPX_AVAILABLE = False
    httpx = None  # type: ignore

try:
    import yaml
    YAML_AVAILABLE = True
except ImportError:
    YAML_AVAILABLE = False
    yaml = None  # type: ignore

try:
    import aiohttp
    AIOHTTP_AVAILABLE = True
except ImportError:
    AIOHTTP_AVAILABLE = False
    aiohttp = None  # type: ignore

logger = logging.getLogger(__name__)

_UNSET = object()

# Windows illegal file characters: < > : " / \ | ? * and ASCII 0-31
WINDOWS_RESERVED_NAMES = frozenset({
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
})


# =====================================================================
# 1. Slug Generation & Safe Filenames
# =====================================================================

def slugify(
    text: str,
    max_length: Optional[int] = None,
    allow_unicode: bool = False,
    separator: str = "-",
    lowercase: bool = True,
) -> str:
    """
    Convert a string into a clean, URL- and filename-safe slug.
    
    Args:
        text: Input string (e.g. video title, prompt, asset name).
        max_length: Optional max characters cap.
        allow_unicode: If True, keep unicode alphabetic characters.
        separator: Character used to replace whitespace and punctuation (default: '-').
        lowercase: Whether to convert to lowercase (default: True).
        
    Returns:
        Clean slug string.
    """
    if not text:
        return ""

    text = str(text)

    # Normalize unicode accents (e.g., é -> e)
    if allow_unicode:
        text = unicodedata.normalize("NFKC", text)
    else:
        text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")

    if lowercase:
        text = text.lower()

    # Replace punctuation and whitespace with separator
    if allow_unicode:
        pattern = r"[^\w\s-]"
    else:
        pattern = r"[^a-zA-Z0-9\s_-]"

    text = re.sub(pattern, "", text)
    # Replace multiple whitespace or hyphens with single separator
    text = re.sub(r"[\s_-]+", separator, text).strip(separator)

    if max_length and len(text) > max_length:
        text = text[:max_length].rstrip(separator)

    return text


def safe_filename(name: str, max_length: int = 255, replacement: str = "_") -> str:
    """
    Sanitize a filename by removing illegal filesystem characters and reserved Windows names.
    Preserves file extension while truncating if name exceeds max_length.
    """
    if not name:
        return "unnamed_file"

    raw_path = Path(name)
    stem = raw_path.stem
    suffix = raw_path.suffix

    # Strip illegal characters: \ / : * ? " < > | and control characters
    clean_stem = re.sub(r'[\\/*?:"<>|\x00-\x1f]', replacement, stem)
    clean_stem = clean_stem.strip(" .")

    # Check for reserved Windows device names
    if clean_stem.upper() in WINDOWS_RESERVED_NAMES:
        clean_stem = f"{clean_stem}_file"

    if not clean_stem:
        clean_stem = "file"

    # Enforce max length while preserving extension
    max_stem_len = max(1, max_length - len(suffix))
    if len(clean_stem) > max_stem_len:
        clean_stem = clean_stem[:max_stem_len].rstrip(" ._")

    return f"{clean_stem}{suffix}"


# =====================================================================
# 2. File Hashing
# =====================================================================

def compute_file_hash(
    file_path: Union[str, Path],
    algorithm: str = "sha256",
    chunk_size: int = 65536,
) -> str:
    """
    Compute streaming cryptographic hash of a file.
    
    Args:
        file_path: Path to the target file.
        algorithm: Hash algorithm name ('sha256', 'md5', 'sha1', etc.).
        chunk_size: Read buffer size in bytes (default: 64KB).
        
    Returns:
        Hexadecimal hash digest string.
    """
    path = Path(file_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"File not found: {path}")

    hasher = hashlib.new(algorithm)
    with open(path, "rb") as f:
        while chunk := f.read(chunk_size):
            hasher.update(chunk)

    return hasher.hexdigest()


def sha256_file(file_path: Union[str, Path], chunk_size: int = 65536) -> str:
    """Convenience helper to compute SHA256 hex digest of a file."""
    return compute_file_hash(file_path, algorithm="sha256", chunk_size=chunk_size)


def md5_file(file_path: Union[str, Path], chunk_size: int = 65536) -> str:
    """Convenience helper to compute MD5 hex digest of a file."""
    return compute_file_hash(file_path, algorithm="md5", chunk_size=chunk_size)


def sha1_file(file_path: Union[str, Path], chunk_size: int = 65536) -> str:
    """Convenience helper to compute SHA1 hex digest of a file."""
    return compute_file_hash(file_path, algorithm="sha1", chunk_size=chunk_size)


def compute_data_hash(data: Union[str, bytes], algorithm: str = "sha256") -> str:
    """Compute cryptographic hash of raw text or bytes in memory."""
    hasher = hashlib.new(algorithm)
    raw = data.encode("utf-8") if isinstance(data, str) else data
    hasher.update(raw)
    return hasher.hexdigest()


# =====================================================================
# 3. Safe Atomic Downloads (Sync + Async)
# =====================================================================

def safe_download(
    url: str,
    destination: Union[str, Path],
    chunk_size: int = 65536,
    timeout: float = 30.0,
    expected_hash: Optional[str] = None,
    hash_algorithm: str = "sha256",
    overwrite: bool = False,
    headers: Optional[Dict[str, str]] = None,
) -> Path:
    """
    Safely download a file from a URL to destination using atomic temporary file write.
    
    Validates HTTP status code, optionally checks hash digest, and guarantees
    no half-downloaded corrupt files remain if the transfer fails.
    Works natively using standard library urllib or httpx.
    """
    dest_path = Path(destination).resolve()

    if dest_path.exists() and not overwrite:
        if expected_hash:
            existing_hash = compute_file_hash(dest_path, algorithm=hash_algorithm)
            if existing_hash.lower() == expected_hash.lower():
                return dest_path
        else:
            return dest_path

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    temp_file = dest_path.with_suffix(f"{dest_path.suffix}.{os.getpid()}_{time.time_ns()}.download.tmp")

    hasher = hashlib.new(hash_algorithm) if expected_hash else None

    req_headers = {
        "User-Agent": "ShortVideoStudio-AIPlatform/1.0",
    }
    if headers:
        req_headers.update(headers)

    try:
        if HTTPX_AVAILABLE:
            with httpx.Client(timeout=timeout, follow_redirects=True, headers=req_headers) as client:
                with client.stream("GET", url) as response:
                    response.raise_for_status()
                    with open(temp_file, "wb") as f:
                        for chunk in response.iter_bytes(chunk_size=chunk_size):
                            if chunk:
                                f.write(chunk)
                                if hasher:
                                    hasher.update(chunk)
                        f.flush()
                        os.fsync(f.fileno())
        else:
            req = urllib.request.Request(url, headers=req_headers)
            with urllib.request.urlopen(req, timeout=timeout) as response:
                with open(temp_file, "wb") as f:
                    while chunk := response.read(chunk_size):
                        f.write(chunk)
                        if hasher:
                            hasher.update(chunk)
                    f.flush()
                    os.fsync(f.fileno())

        if expected_hash and hasher:
            actual_hash = hasher.hexdigest()
            if actual_hash.lower() != expected_hash.lower():
                raise ValueError(
                    f"Hash verification failed for {url}. "
                    f"Expected {expected_hash}, got {actual_hash}"
                )

        # Atomic replacement
        os.replace(temp_file, dest_path)
        return dest_path

    except Exception as exc:
        if temp_file.exists():
            try:
                temp_file.unlink()
            except OSError:
                pass
        raise RuntimeError(f"Failed to download from {url} to {dest_path}: {exc}") from exc


async def safe_download_async(
    url: str,
    destination: Union[str, Path],
    chunk_size: int = 65536,
    timeout: float = 30.0,
    expected_hash: Optional[str] = None,
    hash_algorithm: str = "sha256",
    overwrite: bool = False,
    headers: Optional[Dict[str, str]] = None,
) -> Path:
    """
    Asynchronous streaming download with checksum verification and atomic write.
    Uses httpx or aiohttp if available; gracefully falls back to thread execution.
    """
    dest_path = Path(destination).resolve()

    if dest_path.exists() and not overwrite:
        if expected_hash:
            existing_hash = compute_file_hash(dest_path, algorithm=hash_algorithm)
            if existing_hash.lower() == expected_hash.lower():
                return dest_path
        else:
            return dest_path

    if HTTPX_AVAILABLE:
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        temp_file = dest_path.with_suffix(f"{dest_path.suffix}.{os.getpid()}_{time.time_ns()}.async_download.tmp")
        hasher = hashlib.new(hash_algorithm) if expected_hash else None
        req_headers = {"User-Agent": "ShortVideoStudio-AIPlatform/1.0"}
        if headers:
            req_headers.update(headers)

        try:
            async with httpx.AsyncClient(timeout=timeout, follow_redirects=True, headers=req_headers) as client:
                async with client.stream("GET", url) as response:
                    response.raise_for_status()
                    with open(temp_file, "wb") as f:
                        async for chunk in response.aiter_bytes(chunk_size=chunk_size):
                            if chunk:
                                f.write(chunk)
                                if hasher:
                                    hasher.update(chunk)
                        f.flush()
                        os.fsync(f.fileno())

            if expected_hash and hasher:
                actual_hash = hasher.hexdigest()
                if actual_hash.lower() != expected_hash.lower():
                    raise ValueError(
                        f"Hash verification failed for {url}. "
                        f"Expected {expected_hash}, got {actual_hash}"
                    )

            os.replace(temp_file, dest_path)
            return dest_path
        except Exception as exc:
            if temp_file.exists():
                try:
                    temp_file.unlink()
                except OSError:
                    pass
            raise RuntimeError(f"Async download failed from {url} to {dest_path}: {exc}") from exc

    elif AIOHTTP_AVAILABLE:
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        temp_file = dest_path.with_suffix(f"{dest_path.suffix}.{os.getpid()}_{time.time_ns()}.async_download.tmp")
        hasher = hashlib.new(hash_algorithm) if expected_hash else None
        req_headers = {"User-Agent": "ShortVideoStudio-AIPlatform/1.0"}
        if headers:
            req_headers.update(headers)
        client_timeout = aiohttp.ClientTimeout(total=timeout)

        try:
            async with aiohttp.ClientSession(headers=req_headers, timeout=client_timeout) as session:
                async with session.get(url) as response:
                    if response.status >= 400:
                        raise RuntimeError(f"HTTP Error {response.status}: {response.reason}")

                    with open(temp_file, "wb") as f:
                        async for chunk in response.content.iter_chunked(chunk_size):
                            if chunk:
                                f.write(chunk)
                                if hasher:
                                    hasher.update(chunk)
                        f.flush()
                        os.fsync(f.fileno())

            if expected_hash and hasher:
                actual_hash = hasher.hexdigest()
                if actual_hash.lower() != expected_hash.lower():
                    raise ValueError(
                        f"Hash verification failed for {url}. "
                        f"Expected {expected_hash}, got {actual_hash}"
                    )

            os.replace(temp_file, dest_path)
            return dest_path
        except Exception as exc:
            if temp_file.exists():
                try:
                    temp_file.unlink()
                except OSError:
                    pass
            raise RuntimeError(f"Async download failed from {url} to {dest_path}: {exc}") from exc

    else:
        return await asyncio.to_thread(
            safe_download,
            url=url,
            destination=destination,
            chunk_size=chunk_size,
            timeout=timeout,
            expected_hash=expected_hash,
            hash_algorithm=hash_algorithm,
            overwrite=overwrite,
            headers=headers,
        )


# =====================================================================
# 4. Safe Temporary Directories and Files
# =====================================================================

def _robust_rmtree(path: Path, retries: int = 3, delay: float = 0.1) -> None:
    """Safely remove a directory tree handling Windows file lock latency."""
    if not path.exists():
        return
    for attempt in range(retries):
        try:
            shutil.rmtree(path, ignore_errors=False)
            return
        except OSError:
            if attempt < retries - 1:
                time.sleep(delay)
            else:
                shutil.rmtree(path, ignore_errors=True)


@contextlib.contextmanager
def temp_directory(
    prefix: str = "svs_",
    suffix: str = "",
    dir: Optional[Union[str, Path]] = None,
    auto_cleanup: bool = True,
) -> Generator[Path, None, None]:
    """
    Context manager yielding a newly created temporary Path directory.
    Guarantees cleanup on exit with Windows file lock retries.
    """
    parent_dir = str(dir) if dir else None
    if parent_dir:
        Path(parent_dir).mkdir(parents=True, exist_ok=True)

    temp_path = Path(tempfile.mkdtemp(prefix=prefix, suffix=suffix, dir=parent_dir))
    try:
        yield temp_path
    finally:
        if auto_cleanup and temp_path.exists():
            _robust_rmtree(temp_path)


@contextlib.contextmanager
def temp_file(
    prefix: str = "svs_",
    suffix: str = ".tmp",
    dir: Optional[Union[str, Path]] = None,
    auto_cleanup: bool = True,
) -> Generator[Path, None, None]:
    """
    Context manager creating a temporary named file.
    Closes the file descriptor so external processes (ffmpeg, OpenCV) can access it immediately.
    Guarantees unlinking on exit.
    """
    parent_dir = str(dir) if dir else None
    if parent_dir:
        Path(parent_dir).mkdir(parents=True, exist_ok=True)

    fd, path_str = tempfile.mkstemp(prefix=prefix, suffix=suffix, dir=parent_dir)
    os.close(fd)
    file_path = Path(path_str)

    try:
        yield file_path
    finally:
        if auto_cleanup and file_path.exists():
            try:
                file_path.unlink()
            except OSError:
                pass


# =====================================================================
# 5. JSON and YAML Utilities
# =====================================================================

class CustomJSONSerializer(json.JSONEncoder):
    """Custom serializer handling dates, paths, dataclasses, and Pydantic models."""
    def default(self, obj: Any) -> Any:
        if isinstance(obj, (datetime.datetime, datetime.date, datetime.time)):
            return obj.isoformat()
        elif isinstance(obj, Path):
            return str(obj)
        elif isinstance(obj, (set, frozenset)):
            return sorted(list(obj), key=str)
        elif isinstance(obj, Enum):
            return obj.value
        elif dataclasses.is_dataclass(obj) and not isinstance(obj, type):
            return dataclasses.asdict(obj)
        elif hasattr(obj, "model_dump") and callable(obj.model_dump):
            return obj.model_dump(mode="json")
        elif hasattr(obj, "dict") and callable(obj.dict):
            return obj.dict()
        elif hasattr(obj, "__dict__"):
            return {k: v for k, v in obj.__dict__.items() if not k.startswith("_")}
        return super().default(obj)


def read_json(
    path: Union[str, Path],
    encoding: str = "utf-8",
    default: Any = _UNSET,
) -> Any:
    """Read and parse a JSON file. Returns default if provided and file does not exist."""
    file_path = Path(path).resolve()
    if not file_path.is_file():
        if default is not _UNSET:
            return default
        raise FileNotFoundError(f"JSON file not found: {file_path}")

    with open(file_path, "r", encoding=encoding) as f:
        return json.load(f)


def write_json(
    data: Any,
    path: Union[str, Path],
    indent: int = 2,
    encoding: str = "utf-8",
    atomic: bool = True,
    ensure_ascii: bool = False,
) -> Path:
    """
    Write data to JSON file with atomic write support.
    Safely serializes Pydantic models, dataclasses, Paths, dates, and sets.
    """
    target = Path(path).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)

    if not atomic:
        with open(target, "w", encoding=encoding) as f:
            json.dump(data, f, cls=CustomJSONSerializer, indent=indent, ensure_ascii=ensure_ascii)
        return target

    temp_path = target.with_suffix(f"{target.suffix}.{os.getpid()}_{time.time_ns()}.json.tmp")
    try:
        with open(temp_path, "w", encoding=encoding) as f:
            json.dump(data, f, cls=CustomJSONSerializer, indent=indent, ensure_ascii=ensure_ascii)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_path, target)
        return target
    except Exception:
        if temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass
        raise


def read_yaml(
    path: Union[str, Path],
    encoding: str = "utf-8",
    default: Any = _UNSET,
) -> Any:
    """Read and parse a YAML file. Returns default if provided and file does not exist."""
    if not YAML_AVAILABLE:
        raise ImportError("PyYAML is not installed. Please install 'pyyaml' to use YAML utilities.")

    file_path = Path(path).resolve()
    if not file_path.is_file():
        if default is not _UNSET:
            return default
        raise FileNotFoundError(f"YAML file not found: {file_path}")

    with open(file_path, "r", encoding=encoding) as f:
        return yaml.safe_load(f)


def write_yaml(
    data: Any,
    path: Union[str, Path],
    encoding: str = "utf-8",
    atomic: bool = True,
    default_flow_style: bool = False,
) -> Path:
    """Write data to a YAML file with atomic write support."""
    if not YAML_AVAILABLE:
        raise ImportError("PyYAML is not installed. Please install 'pyyaml' to use YAML utilities.")

    target = Path(path).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)

    # Normalize data for YAML
    raw_json = json.loads(json.dumps(data, cls=CustomJSONSerializer))

    if not atomic:
        with open(target, "w", encoding=encoding) as f:
            yaml.safe_dump(raw_json, f, default_flow_style=default_flow_style, sort_keys=False)
        return target

    temp_path = target.with_suffix(f"{target.suffix}.{os.getpid()}_{time.time_ns()}.yaml.tmp")
    try:
        with open(temp_path, "w", encoding=encoding) as f:
            yaml.safe_dump(raw_json, f, default_flow_style=default_flow_style, sort_keys=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_path, target)
        return target
    except Exception:
        if temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass
        raise


def parse_json_safe(text: str, default: Any = None) -> Any:
    """Parse JSON string safely returning default on SyntaxError/ValueError."""
    try:
        return json.loads(text)
    except Exception:
        return default


def parse_yaml_safe(text: str, default: Any = None) -> Any:
    """Parse YAML string safely returning default on parser error."""
    if not YAML_AVAILABLE:
        return default
    try:
        return yaml.safe_load(text)
    except Exception:
        return default


# =====================================================================
# 6. Path and Filesystem Utilities
# =====================================================================

def ensure_dir(path: Union[str, Path]) -> Path:
    """Ensure directory exists and return resolved Path."""
    p = Path(path).resolve()
    p.mkdir(parents=True, exist_ok=True)
    return p


def sanitize_path(
    path: Union[str, Path],
    base_dir: Optional[Union[str, Path]] = None,
) -> Path:
    """
    Resolve path and prevent directory traversal outside `base_dir`.
    
    Raises:
        ValueError: If resolved path falls outside base_dir.
    """
    target = Path(path).resolve()
    if base_dir is not None:
        base = Path(base_dir).resolve()
        try:
            target.relative_to(base)
        except ValueError:
            raise ValueError(f"Path traversal detected: {target} is outside base {base}")
    return target


def format_bytes(size_bytes: Union[int, float]) -> str:
    """Format raw byte counts into human-readable strings (e.g. '12.4 MB')."""
    if size_bytes < 0:
        return "0 B"
    units = ["B", "KB", "MB", "GB", "TB", "PB"]
    val = float(size_bytes)
    for unit in units:
        if val < 1024.0 or unit == units[-1]:
            return f"{val:.1f} {unit}" if unit != "B" else f"{int(val)} B"
        val /= 1024.0
    return f"{val:.1f} PB"


def get_file_size(path: Union[str, Path], human_readable: bool = False) -> Union[int, str]:
    """Return size of a file in bytes or human-readable string."""
    p = Path(path).resolve()
    if not p.is_file():
        raise FileNotFoundError(f"File not found: {p}")
    size = p.stat().st_size
    return format_bytes(size) if human_readable else size


def find_files(
    directory: Union[str, Path],
    extensions: Optional[Union[str, List[str], Set[str]]] = None,
    recursive: bool = True,
) -> List[Path]:
    """
    Find files in a directory matching given extensions.
    
    Args:
        directory: Root search directory.
        extensions: Extension or list of extensions (e.g. '.mp4', ['.json', '.yaml']).
        recursive: Whether to search recursively in subdirectories.
        
    Returns:
        Sorted list of matching resolved Path objects.
    """
    root = Path(directory).resolve()
    if not root.is_dir():
        return []

    ext_set: Optional[Set[str]] = None
    if extensions:
        if isinstance(extensions, str):
            extensions = [extensions]
        ext_set = {f".{e.lstrip('.').lower()}" for e in extensions}

    results: List[Path] = []
    pattern = "**/*" if recursive else "*"

    for entry in root.glob(pattern):
        if entry.is_file():
            if ext_set is None or entry.suffix.lower() in ext_set:
                results.append(entry)

    return sorted(results)


def get_disk_space(path: Union[str, Path] = ".") -> Dict[str, Union[int, str]]:
    """Return total, used, and free disk space for the given filesystem path."""
    resolved = Path(path).resolve()
    target = resolved if resolved.exists() else resolved.parent
    usage = shutil.disk_usage(str(target))
    return {
        "total_bytes": usage.total,
        "used_bytes": usage.used,
        "free_bytes": usage.free,
        "total": format_bytes(usage.total),
        "used": format_bytes(usage.used),
        "free": format_bytes(usage.free),
        "percent_used": round((usage.used / usage.total) * 100.0, 1) if usage.total > 0 else 0.0,
    }
