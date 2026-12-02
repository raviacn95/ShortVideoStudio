"""Exponential backoff with jitter and exception filtering for sync and async operations.

Provides decorators and runners supporting full/equal/decorrelated jitter,
granular exception filtering, retry callbacks, and async/sync compatibility.
"""

from __future__ import annotations

import asyncio
import functools
import inspect
import logging
import random
import time
from dataclasses import dataclass
from enum import Enum
from typing import (
    Any,
    Awaitable,
    Callable,
    Dict,
    Optional,
    Tuple,
    Type,
    TypeVar,
    Union,
    cast,
    overload,
)

logger = logging.getLogger(__name__)

T = TypeVar("T")
F = TypeVar("F", bound=Callable[..., Any])

# Type alias for exception matching
ExceptionPredicate = Union[
    Type[BaseException],
    Tuple[Type[BaseException], ...],
    Callable[[BaseException], bool],
]


class JitterStrategy(str, Enum):
    """Jitter algorithms for dispersing retry storms."""
    FULL = "full"              # sleep = uniform(0, calculated_delay)
    EQUAL = "equal"            # sleep = (calculated_delay / 2) + uniform(0, calculated_delay / 2)
    DECORRELATED = "decorrelated"  # sleep = min(max_delay, uniform(initial_delay, prev_delay * 3))
    NONE = "none"              # sleep = calculated_delay


@dataclass
class RetryState:
    """Current state information for a retry execution."""
    attempt: int
    delay: float
    elapsed_time: float
    exception: Optional[BaseException]
    fn_name: str
    args: Tuple[Any, ...]
    kwargs: Dict[str, Any]


class MaxRetriesExceededError(Exception):
    """Raised when an operation fails after exhausting all retry attempts."""
    def __init__(self, message: str, last_exception: Optional[BaseException] = None):
        super().__init__(message)
        self.last_exception = last_exception
        if last_exception:
            self.__cause__ = last_exception


def calculate_delay(
    attempt: int,
    initial_delay: float = 1.0,
    max_delay: float = 60.0,
    backoff_factor: float = 2.0,
    jitter: Union[bool, JitterStrategy] = JitterStrategy.FULL,
    prev_delay: Optional[float] = None,
) -> float:
    """
    Calculate sleep duration based on exponential backoff and jitter strategy.
    
    Args:
        attempt: Zero-based or one-based attempt index (clamped >= 1).
        initial_delay: Base delay in seconds.
        max_delay: Upper bound on delay duration in seconds.
        backoff_factor: Multiplier for exponential curve.
        jitter: Jitter strategy or boolean flag.
        prev_delay: Previous delay used (relevant for decorrelated jitter).
    
    Returns:
        Delay time in seconds (float).
    """
    attempt_idx = max(1, attempt)
    raw_delay = initial_delay * (backoff_factor ** (attempt_idx - 1))
    capped_delay = min(max_delay, raw_delay)

    strategy: JitterStrategy
    if isinstance(jitter, bool):
        strategy = JitterStrategy.FULL if jitter else JitterStrategy.NONE
    elif isinstance(jitter, JitterStrategy):
        strategy = jitter
    elif isinstance(jitter, str):
        try:
            strategy = JitterStrategy(jitter.lower())
        except ValueError:
            strategy = JitterStrategy.FULL
    else:
        strategy = JitterStrategy.FULL

    if strategy == JitterStrategy.FULL:
        return random.uniform(0.0, capped_delay)
    elif strategy == JitterStrategy.EQUAL:
        half = capped_delay / 2.0
        return half + random.uniform(0.0, half)
    elif strategy == JitterStrategy.DECORRELATED:
        base = prev_delay if prev_delay is not None else initial_delay
        sleep = random.uniform(initial_delay, base * 3.0)
        return min(max_delay, sleep)
    elif strategy == JitterStrategy.NONE:
        return capped_delay

    return capped_delay


def should_retry(
    exc: BaseException,
    retry_on: ExceptionPredicate = Exception,
    exclude_on: Optional[ExceptionPredicate] = None,
) -> bool:
    """
    Evaluate whether a caught exception qualifies for a retry.
    
    Args:
        exc: The exception instance raised.
        retry_on: Exception class, tuple of classes, or predicate function returning bool.
        exclude_on: Exception class, tuple of classes, or predicate function returning bool for exclusions.
        
    Returns:
        True if the exception should trigger a retry, False otherwise.
    """
    # 1. Check exclusions first
    if exclude_on is not None:
        if isinstance(exclude_on, (type, tuple)):
            if isinstance(exc, exclude_on):
                return False
        elif callable(exclude_on):
            try:
                if exclude_on(exc):
                    return False
            except Exception:
                pass

    # 2. Check retry conditions
    if isinstance(retry_on, (type, tuple)):
        return isinstance(exc, retry_on)
    elif callable(retry_on):
        try:
            return bool(retry_on(exc))
        except Exception:
            return False

    return False


def is_transient_network_error(exc: BaseException) -> bool:
    """
    Heuristic helper to detect transient network, HTTP 429/5xx, and timeout errors.
    """
    # Standard connection / timeout errors
    if isinstance(exc, (ConnectionError, TimeoutError, OSError)):
        return True

    # Check common HTTP status codes if present on exception object
    status_code = getattr(exc, "status_code", None) or getattr(exc, "status", None)
    if isinstance(status_code, int):
        if status_code in (408, 429, 500, 502, 503, 504):
            return True
        if 400 <= status_code < 500 and status_code != 429:
            return False

    msg = str(exc).lower()
    transient_markers = [
        "rate limit",
        "too many requests",
        "connection reset",
        "remote end closed",
        "timed out",
        "timeout",
        "service unavailable",
        "bad gateway",
        "internal server error",
        "temporarily unavailable",
    ]
    return any(marker in msg for marker in transient_markers)


def _invoke_callback(
    callback: Optional[Callable[[RetryState], Any]],
    state: RetryState,
) -> Optional[Awaitable[Any]]:
    """Invoke callback handling both sync and async callbacks cleanly."""
    if callback is None:
        return None
    try:
        res = callback(state)
        if inspect.isawaitable(res):
            return res
    except Exception as cb_err:
        logger.warning("Error in retry callback %s: %s", callback, cb_err)
    return None


def sync_retry(
    max_retries: int = 3,
    initial_delay: float = 1.0,
    max_delay: float = 60.0,
    backoff_factor: float = 2.0,
    jitter: Union[bool, JitterStrategy] = JitterStrategy.FULL,
    retry_on: ExceptionPredicate = Exception,
    exclude_on: Optional[ExceptionPredicate] = None,
    on_retry: Optional[Callable[[RetryState], None]] = None,
    on_giveup: Optional[Callable[[RetryState], None]] = None,
    reraise: bool = True,
    fallback: Any = None,
) -> Callable[[Callable[..., T]], Callable[..., T]]:
    """
    Decorator for retrying synchronous functions with exponential backoff and jitter.
    """
    def decorator(fn: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> T:
            start_time = time.monotonic()
            attempt = 0
            prev_delay = initial_delay

            while True:
                attempt += 1
                try:
                    return fn(*args, **kwargs)
                except BaseException as exc:
                    elapsed = time.monotonic() - start_time
                    matches_retry = should_retry(exc, retry_on=retry_on, exclude_on=exclude_on)

                    if not matches_retry or attempt > max_retries:
                        state = RetryState(
                            attempt=attempt,
                            delay=0.0,
                            elapsed_time=elapsed,
                            exception=exc,
                            fn_name=fn.__name__,
                            args=args,
                            kwargs=kwargs,
                        )
                        _invoke_callback(on_giveup, state)
                        if reraise:
                            raise
                        return cast(T, fallback)

                    # Compute delay
                    delay = calculate_delay(
                        attempt=attempt,
                        initial_delay=initial_delay,
                        max_delay=max_delay,
                        backoff_factor=backoff_factor,
                        jitter=jitter,
                        prev_delay=prev_delay,
                    )
                    prev_delay = delay

                    state = RetryState(
                        attempt=attempt,
                        delay=delay,
                        elapsed_time=elapsed,
                        exception=exc,
                        fn_name=fn.__name__,
                        args=args,
                        kwargs=kwargs,
                    )
                    _invoke_callback(on_retry, state)
                    logger.debug(
                        "Retry attempt %d/%d for %s failed with %s; sleeping %.2fs",
                        attempt,
                        max_retries,
                        fn.__name__,
                        type(exc).__name__,
                        delay,
                    )
                    time.sleep(delay)

        return wrapper
    return decorator


def async_retry(
    max_retries: int = 3,
    initial_delay: float = 1.0,
    max_delay: float = 60.0,
    backoff_factor: float = 2.0,
    jitter: Union[bool, JitterStrategy] = JitterStrategy.FULL,
    retry_on: ExceptionPredicate = Exception,
    exclude_on: Optional[ExceptionPredicate] = None,
    on_retry: Optional[Callable[[RetryState], Any]] = None,
    on_giveup: Optional[Callable[[RetryState], Any]] = None,
    reraise: bool = True,
    fallback: Any = None,
) -> Callable[[Callable[..., Awaitable[T]]], Callable[..., Awaitable[T]]]:
    """
    Decorator for retrying asynchronous coroutine functions with exponential backoff and jitter.
    """
    def decorator(fn: Callable[..., Awaitable[T]]) -> Callable[..., Awaitable[T]]:
        @functools.wraps(fn)
        async def wrapper(*args: Any, **kwargs: Any) -> T:
            start_time = time.monotonic()
            attempt = 0
            prev_delay = initial_delay

            while True:
                attempt += 1
                try:
                    return await fn(*args, **kwargs)
                except BaseException as exc:
                    elapsed = time.monotonic() - start_time
                    matches_retry = should_retry(exc, retry_on=retry_on, exclude_on=exclude_on)

                    if not matches_retry or attempt > max_retries:
                        state = RetryState(
                            attempt=attempt,
                            delay=0.0,
                            elapsed_time=elapsed,
                            exception=exc,
                            fn_name=fn.__name__,
                            args=args,
                            kwargs=kwargs,
                        )
                        fut = _invoke_callback(on_giveup, state)
                        if fut is not None:
                            await fut
                        if reraise:
                            raise
                        return cast(T, fallback)

                    # Compute delay
                    delay = calculate_delay(
                        attempt=attempt,
                        initial_delay=initial_delay,
                        max_delay=max_delay,
                        backoff_factor=backoff_factor,
                        jitter=jitter,
                        prev_delay=prev_delay,
                    )
                    prev_delay = delay

                    state = RetryState(
                        attempt=attempt,
                        delay=delay,
                        elapsed_time=elapsed,
                        exception=exc,
                        fn_name=fn.__name__,
                        args=args,
                        kwargs=kwargs,
                    )
                    fut = _invoke_callback(on_retry, state)
                    if fut is not None:
                        await fut

                    logger.debug(
                        "Async retry attempt %d/%d for %s failed with %s; sleeping %.2fs",
                        attempt,
                        max_retries,
                        fn.__name__,
                        type(exc).__name__,
                        delay,
                    )
                    await asyncio.sleep(delay)

        return wrapper
    return decorator


def retry(
    max_retries: int = 3,
    initial_delay: float = 1.0,
    max_delay: float = 60.0,
    backoff_factor: float = 2.0,
    jitter: Union[bool, JitterStrategy] = JitterStrategy.FULL,
    retry_on: ExceptionPredicate = Exception,
    exclude_on: Optional[ExceptionPredicate] = None,
    on_retry: Optional[Callable[[RetryState], Any]] = None,
    on_giveup: Optional[Callable[[RetryState], Any]] = None,
    reraise: bool = True,
    fallback: Any = None,
) -> Callable[[F], F]:
    """
    Universal retry decorator supporting BOTH synchronous and asynchronous functions.
    Inspects target function and automatically delegates to async_retry or sync_retry.
    """
    def decorator(fn: F) -> F:
        if inspect.iscoroutinefunction(fn):
            return cast(
                F,
                async_retry(
                    max_retries=max_retries,
                    initial_delay=initial_delay,
                    max_delay=max_delay,
                    backoff_factor=backoff_factor,
                    jitter=jitter,
                    retry_on=retry_on,
                    exclude_on=exclude_on,
                    on_retry=on_retry,
                    on_giveup=on_giveup,
                    reraise=reraise,
                    fallback=fallback,
                )(fn),
            )
        else:
            return cast(
                F,
                sync_retry(
                    max_retries=max_retries,
                    initial_delay=initial_delay,
                    max_delay=max_delay,
                    backoff_factor=backoff_factor,
                    jitter=jitter,
                    retry_on=retry_on,
                    exclude_on=exclude_on,
                    on_retry=on_retry,
                    on_giveup=on_giveup,
                    reraise=reraise,
                    fallback=fallback,
                )(fn),
            )

    return decorator


def retry_call(
    fn: Callable[..., T],
    *args: Any,
    max_retries: int = 3,
    initial_delay: float = 1.0,
    max_delay: float = 60.0,
    backoff_factor: float = 2.0,
    jitter: Union[bool, JitterStrategy] = JitterStrategy.FULL,
    retry_on: ExceptionPredicate = Exception,
    exclude_on: Optional[ExceptionPredicate] = None,
    on_retry: Optional[Callable[[RetryState], None]] = None,
    on_giveup: Optional[Callable[[RetryState], None]] = None,
    reraise: bool = True,
    fallback: Any = None,
    **kwargs: Any,
) -> T:
    """Procedurally call a synchronous function with retries without explicit decorator."""
    decorated = sync_retry(
        max_retries=max_retries,
        initial_delay=initial_delay,
        max_delay=max_delay,
        backoff_factor=backoff_factor,
        jitter=jitter,
        retry_on=retry_on,
        exclude_on=exclude_on,
        on_retry=on_retry,
        on_giveup=on_giveup,
        reraise=reraise,
        fallback=fallback,
    )(fn)
    return decorated(*args, **kwargs)


async def retry_call_async(
    fn: Callable[..., Awaitable[T]],
    *args: Any,
    max_retries: int = 3,
    initial_delay: float = 1.0,
    max_delay: float = 60.0,
    backoff_factor: float = 2.0,
    jitter: Union[bool, JitterStrategy] = JitterStrategy.FULL,
    retry_on: ExceptionPredicate = Exception,
    exclude_on: Optional[ExceptionPredicate] = None,
    on_retry: Optional[Callable[[RetryState], Any]] = None,
    on_giveup: Optional[Callable[[RetryState], Any]] = None,
    reraise: bool = True,
    fallback: Any = None,
    **kwargs: Any,
) -> T:
    """Procedurally call an asynchronous coroutine function with retries without explicit decorator."""
    decorated = async_retry(
        max_retries=max_retries,
        initial_delay=initial_delay,
        max_delay=max_delay,
        backoff_factor=backoff_factor,
        jitter=jitter,
        retry_on=retry_on,
        exclude_on=exclude_on,
        on_retry=on_retry,
        on_giveup=on_giveup,
        reraise=reraise,
        fallback=fallback,
    )(fn)
    return await decorated(*args, **kwargs)
