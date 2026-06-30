"""
Generic retry mechanism

Provides exponential backoff retry functionality, suitable for external API
calls, network requests, and similar scenarios.
"""

import asyncio
import logging
import random
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


@dataclass
class RetryConfig:
    """Retry config"""
    max_attempts: int = 3
    base_delay: float = 1.0
    max_delay: float = 30.0
    jitter_factor: float = 0.1  # Random jitter ratio


def is_retryable_error(error: Exception, retryable_patterns: list[str]) -> bool:
    """
    Determine whether an error is retryable

    Args:
        error: The exception object
        retryable_patterns: List of retryable error patterns (e.g. ["429", "rate_limit"])

    Returns:
        bool: Whether the error is retryable
    """
    error_str = str(error).lower()
    return any(pattern.lower() in error_str for pattern in retryable_patterns)


async def retry_with_backoff(
    func: Callable[..., Awaitable[T]],
    *args: Any,
    config: RetryConfig | None = None,
    retryable_patterns: list[str] | None = None,
    context: str = "",
    **kwargs: Any,
) -> T:
    """
    Execute an async function with exponential backoff retry

    Args:
        func: The async function to execute
        *args: Positional arguments passed to the function
        config: Retry config
        retryable_patterns: List of retryable error patterns
        context: Log context identifier
        **kwargs: Keyword arguments passed to the function

    Returns:
        The function's return value

    Raises:
        Exception: When retries are exhausted or a non-retryable error occurs
    """
    if config is None:
        config = RetryConfig()

    if retryable_patterns is None:
        retryable_patterns = ["429", "rate_limit", "resource_exhausted"]

    last_error: Exception | None = None

    for attempt in range(1, config.max_attempts + 1):
        try:
            result = await func(*args, **kwargs)

            # Log on successful retry
            if attempt > 1:
                logger.info(f"[{context}] Retry succeeded on attempt {attempt}")

            return result

        except Exception as e:
            last_error = e

            # Check whether the error is retryable
            if not is_retryable_error(e, retryable_patterns):
                raise

            # If this is the last attempt, give up retrying
            if attempt >= config.max_attempts:
                logger.error(
                    f"[{context}] Retries exhausted after {config.max_attempts} attempts"
                )
                raise

            # Compute delay (exponential backoff + random jitter)
            delay = min(config.base_delay * (2 ** (attempt - 1)), config.max_delay)
            jitter = random.uniform(0, delay * config.jitter_factor)
            actual_delay = delay + jitter

            logger.warning(
                f"[{context}] Attempt {attempt}/{config.max_attempts} failed, "
                f"retrying in {actual_delay:.2f}s: {e}"
            )

            await asyncio.sleep(actual_delay)

    # This should not be reached in practice
    if last_error:
        raise last_error
    raise RuntimeError("Unexpected retry loop exit")


class RetryableOperation:
    """
    Decorator class for retryable operations

    Usage:
        @RetryableOperation(config=RetryConfig(max_attempts=5))
        async def my_api_call():
            ...
    """

    def __init__(
        self,
        config: RetryConfig | None = None,
        retryable_patterns: list[str] | None = None,
    ):
        self.config = config or RetryConfig()
        self.retryable_patterns = retryable_patterns

    def __call__(
        self, func: Callable[..., Awaitable[T]]
    ) -> Callable[..., Awaitable[T]]:
        async def wrapper(*args: Any, **kwargs: Any) -> T:
            return await retry_with_backoff(
                func,
                *args,
                config=self.config,
                retryable_patterns=self.retryable_patterns,
                context=func.__name__,
                **kwargs,
            )
        return wrapper
