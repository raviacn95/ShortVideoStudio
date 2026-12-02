"""Structured logging subsystem with Rich console output, rotating file handlers,
JSON formatting, context binding, and execution timing utilities.
"""

from __future__ import annotations

import collections.abc
import contextlib
import datetime
import functools
import inspect
import json
import logging
import os
import sys
import time
import traceback
from logging.handlers import RotatingFileHandler, TimedRotatingFileHandler
from pathlib import Path
from typing import (
    Any,
    Callable,
    Dict,
    Generator,
    Optional,
    TypeVar,
    Union,
    cast,
)

try:
    from rich.console import Console
    from rich.logging import RichHandler
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False
    Console = None  # type: ignore
    RichHandler = None  # type: ignore

F = TypeVar("F", bound=Callable[..., Any])
T = TypeVar("T")

# Standard LogRecord attributes to exclude from extra dictionary
RESERVED_LOG_RECORD_ATTRS = frozenset({
    "args",
    "asctime",
    "created",
    "exc_info",
    "exc_text",
    "filename",
    "funcName",
    "levelname",
    "levelno",
    "lineno",
    "module",
    "msecs",
    "message",
    "msg",
    "name",
    "pathname",
    "process",
    "processName",
    "relativeCreated",
    "stack_info",
    "thread",
    "threadName",
    "taskName",
})


class StructuredJSONFormatter(logging.Formatter):
    """
    Formats log records into single-line JSON objects with ISO timestamps,
    caller metadata, exception tracebacks, and custom extra properties.
    """
    def __init__(self, include_location: bool = True):
        super().__init__()
        self.include_location = include_location

    def format(self, record: logging.LogRecord) -> str:
        record_dict = record.__dict__
        
        # Calculate ISO 8601 UTC timestamp
        dt = datetime.datetime.fromtimestamp(record.created, tz=datetime.timezone.utc)
        iso_ts = dt.isoformat()

        entry: Dict[str, Any] = {
            "timestamp": iso_ts,
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        if self.include_location:
            entry["location"] = {
                "module": record.module,
                "function": record.funcName,
                "line": record.lineno,
                "process": record.process,
                "thread": record.threadName,
            }

        # Extract custom extra attributes passed to logger
        extras = {
            k: v
            for k, v in record_dict.items()
            if k not in RESERVED_LOG_RECORD_ATTRS and not k.startswith("_")
        }
        if extras:
            # Ensure serializable extras
            entry["extra"] = self._make_serializable(extras)

        # Handle exception information
        if record.exc_info:
            entry["exception"] = {
                "type": record.exc_info[0].__name__ if record.exc_info[0] else "Exception",
                "message": str(record.exc_info[1]),
                "traceback": traceback.format_exception(*record.exc_info),
            }
        elif record.exc_text:
            entry["exception"] = {"traceback": record.exc_text}

        return json.dumps(entry, default=str, ensure_ascii=False)

    def _make_serializable(self, val: Any) -> Any:
        if isinstance(val, (str, int, float, bool, type(None))):
            return val
        elif isinstance(val, (datetime.datetime, datetime.date)):
            return val.isoformat()
        elif isinstance(val, Path):
            return str(val)
        elif isinstance(val, dict):
            return {str(k): self._make_serializable(v) for k, v in val.items()}
        elif isinstance(val, (list, tuple, set)):
            return [self._make_serializable(x) for x in val]
        return str(val)


class ContextualLogger(logging.LoggerAdapter):
    """
    LoggerAdapter allowing context binding (e.g. correlation_id, job_id, user_id).
    """
    def __init__(self, logger: logging.Logger, extra: Optional[Dict[str, Any]] = None):
        super().__init__(logger, extra or {})

    def process(self, msg: Any, kwargs: Any) -> tuple[Any, Any]:
        extra_dict = kwargs.setdefault("extra", {})
        if self.extra:
            for k, v in self.extra.items():
                if k not in extra_dict:
                    extra_dict[k] = v
        return msg, kwargs

    def bind(self, **kwargs: Any) -> ContextualLogger:
        """Create a new ContextualLogger extending existing context."""
        merged = dict(self.extra)
        merged.update(kwargs)
        return ContextualLogger(self.logger, merged)


class Timer:
    """
    Execution timer context manager and manual stopwatch with sub-millisecond precision.
    """
    def __init__(
        self,
        name: Optional[str] = None,
        logger: Optional[Union[logging.Logger, ContextualLogger]] = None,
        level: int = logging.INFO,
        log_on_exit: bool = True,
        extra: Optional[Dict[str, Any]] = None,
    ):
        self.name = name or "Operation"
        self.logger = logger
        self.level = level
        self.log_on_exit = log_on_exit
        self.extra = extra or {}
        self.start_time: float = 0.0
        self.end_time: float = 0.0
        self.elapsed_seconds: float = 0.0
        self.is_running: bool = False

    def start(self) -> Timer:
        """Start the timer."""
        self.start_time = time.perf_counter()
        self.is_running = True
        return self

    def stop(self) -> float:
        """Stop the timer and calculate elapsed seconds."""
        if self.is_running:
            self.end_time = time.perf_counter()
            self.elapsed_seconds = self.end_time - self.start_time
            self.is_running = False
        return self.elapsed_seconds

    @property
    def elapsed_ms(self) -> float:
        """Elapsed time in milliseconds."""
        if self.is_running:
            return (time.perf_counter() - self.start_time) * 1000.0
        return self.elapsed_seconds * 1000.0

    def __enter__(self) -> Timer:
        self.start()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.stop()
        if self.log_on_exit and self.logger:
            merged_extra = dict(self.extra)
            merged_extra.update({
                "timer_name": self.name,
                "elapsed_ms": round(self.elapsed_ms, 2),
                "elapsed_seconds": round(self.elapsed_seconds, 4),
            })
            if exc_type is not None:
                self.logger.log(
                    logging.ERROR,
                    f"[Timer] {self.name} FAILED after {self.elapsed_ms:.2f}ms with {exc_type.__name__}: {exc_val}",
                    extra=merged_extra,
                )
            else:
                self.logger.log(
                    self.level,
                    f"[Timer] {self.name} completed in {self.elapsed_ms:.2f}ms",
                    extra=merged_extra,
                )


def timed(
    name: Optional[str] = None,
    logger: Optional[Union[logging.Logger, ContextualLogger]] = None,
    level: int = logging.INFO,
    log_args: bool = False,
    log_result: bool = False,
) -> Callable[[F], F]:
    """
    Decorator measuring execution duration of sync or async functions.
    Logs execution time and injects duration metadata into logs.
    """
    def decorator(fn: F) -> F:
        op_name = name or fn.__name__

        if inspect.iscoroutinefunction(fn):
            @functools.wraps(fn)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                active_logger = logger or logging.getLogger(fn.__module__)
                extra_meta: Dict[str, Any] = {"fn_name": fn.__name__}
                if log_args:
                    extra_meta["fn_args"] = str(args)[:200]
                    extra_meta["fn_kwargs"] = str(kwargs)[:200]

                start = time.perf_counter()
                try:
                    result = await fn(*args, **kwargs)
                    elapsed_ms = (time.perf_counter() - start) * 1000.0
                    extra_meta["elapsed_ms"] = round(elapsed_ms, 2)
                    if log_result:
                        extra_meta["fn_result"] = str(result)[:200]

                    active_logger.log(
                        level,
                        f"[Timer] {op_name} executed in {elapsed_ms:.2f}ms",
                        extra=extra_meta,
                    )
                    return result
                except Exception as exc:
                    elapsed_ms = (time.perf_counter() - start) * 1000.0
                    extra_meta["elapsed_ms"] = round(elapsed_ms, 2)
                    active_logger.log(
                        logging.ERROR,
                        f"[Timer] {op_name} failed after {elapsed_ms:.2f}ms with {type(exc).__name__}: {exc}",
                        extra=extra_meta,
                    )
                    raise

            return cast(F, async_wrapper)
        else:
            @functools.wraps(fn)
            def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
                active_logger = logger or logging.getLogger(fn.__module__)
                extra_meta: Dict[str, Any] = {"fn_name": fn.__name__}
                if log_args:
                    extra_meta["fn_args"] = str(args)[:200]
                    extra_meta["fn_kwargs"] = str(kwargs)[:200]

                start = time.perf_counter()
                try:
                    result = fn(*args, **kwargs)
                    elapsed_ms = (time.perf_counter() - start) * 1000.0
                    extra_meta["elapsed_ms"] = round(elapsed_ms, 2)
                    if log_result:
                        extra_meta["fn_result"] = str(result)[:200]

                    active_logger.log(
                        level,
                        f"[Timer] {op_name} executed in {elapsed_ms:.2f}ms",
                        extra=extra_meta,
                    )
                    return result
                except Exception as exc:
                    elapsed_ms = (time.perf_counter() - start) * 1000.0
                    extra_meta["elapsed_ms"] = round(elapsed_ms, 2)
                    active_logger.log(
                        logging.ERROR,
                        f"[Timer] {op_name} failed after {elapsed_ms:.2f}ms with {type(exc).__name__}: {exc}",
                        extra=extra_meta,
                    )
                    raise

            return cast(F, sync_wrapper)

    return decorator


def get_logger(
    name: str = "ai_platform",
    level: Union[str, int] = "INFO",
    log_file: Optional[Union[str, Path]] = None,
    json_format: bool = False,
    use_rich: bool = True,
    max_bytes: int = 10 * 1024 * 1024,
    backup_count: int = 5,
    enable_console: bool = True,
) -> logging.Logger:
    """
    Create or retrieve a configured logger with Rich console styling,
    file rotation, and optional JSON structuring.
    
    Args:
        name: Logger name hierarchy.
        level: Minimum log level string ("DEBUG", "INFO", etc.) or int.
        log_file: Optional file path for log persistence.
        json_format: Whether file logs should be formatted as structured JSON lines.
        use_rich: Whether to use RichHandler for console output (if rich is installed).
        max_bytes: Maximum size in bytes before rotating log file.
        backup_count: Number of rotated backup log files to retain.
        enable_console: Whether to attach console stdout handler.
        
    Returns:
        Configured standard logging.Logger instance.
    """
    logger = logging.getLogger(name)

    log_level = getattr(logging, level.upper()) if isinstance(level, str) else level
    logger.setLevel(log_level)

    # Avoid duplicate handlers if already configured
    if logger.handlers:
        return logger

    logger.propagate = False

    # 1. Console Handler
    if enable_console:
        if use_rich and RICH_AVAILABLE:
            console_handler = RichHandler(
                rich_tracebacks=True,
                show_time=True,
                show_path=False,
                markup=True,
            )
            console_handler.setLevel(log_level)
            formatter = logging.Formatter("%(message)s")
            console_handler.setFormatter(formatter)
            logger.addHandler(console_handler)
        else:
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(log_level)
            standard_fmt = logging.Formatter(
                fmt="[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
            console_handler.setFormatter(standard_fmt)
            logger.addHandler(console_handler)

    # 2. Rotating File Handler
    if log_file:
        file_path = Path(log_file).resolve()
        file_path.parent.mkdir(parents=True, exist_ok=True)

        file_handler = RotatingFileHandler(
            filename=str(file_path),
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding="utf-8",
        )
        file_handler.setLevel(log_level)

        if json_format:
            file_handler.setFormatter(StructuredJSONFormatter())
        else:
            file_formatter = logging.Formatter(
                fmt="%(asctime)s [%(levelname)s] %(name)s (%(filename)s:%(lineno)d): %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
            file_handler.setFormatter(file_formatter)

        logger.addHandler(file_handler)

    return logger


def configure_logging(
    level: Union[str, int] = "INFO",
    log_dir: Optional[Union[str, Path]] = None,
    log_file_name: str = "ai_platform.log",
    json_format: bool = False,
    use_rich: bool = True,
    max_bytes: int = 10 * 1024 * 1024,
    backup_count: int = 5,
) -> logging.Logger:
    """
    Global setup configuring root/base logger for the entire application.
    """
    log_path = None
    if log_dir is not None:
        log_path = Path(log_dir) / log_file_name
    elif os.getenv("LOG_DIR"):
        log_path = Path(os.environ["LOG_DIR"]) / log_file_name

    root_logger = get_logger(
        name="ai_platform",
        level=level,
        log_file=log_path,
        json_format=json_format,
        use_rich=use_rich,
        max_bytes=max_bytes,
        backup_count=backup_count,
    )
    return root_logger


# Default platform logger instance
default_logger: logging.Logger = get_logger()
