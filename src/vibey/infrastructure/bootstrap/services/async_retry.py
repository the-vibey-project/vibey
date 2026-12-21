# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A bounded async retry with an explicit list of waits.

The family's retry was sync only (``Retry.build_retry`` wraps a sync function); the surface
lanes' operations are async (ADR-0047 §8, §12), and 10.e closes a family gap in the family.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable, Sequence

from vibey.infrastructure.bootstrap.services.interfaces.async_retry_interface import (
    AsyncRetryInterface,
)


class AsyncRetry(AsyncRetryInterface):
    """Tenacity-backed async retry: at most ``len(backoff_seconds) + 1`` attempts.

    The waits are declared rather than derived, so a caller's configured list is exactly
    what happens. The last exception is re-raised unchanged, never ``RetryError``, and every
    retry is logged at WARNING. One instance serves concurrent calls: it keeps no
    per-call state.
    """

    def __init__(
        self,
        *,
        operation: str,
        backoff_seconds: Sequence[float],
        retry_if: Callable[[BaseException], bool],
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        if not operation:
            raise ValueError("operation must not be empty")
        waits = tuple(backoff_seconds)
        if any(wait < 0 for wait in waits):
            raise ValueError(f"backoff_seconds must not be negative: {waits}")
        self._operation = operation
        self._backoff_seconds = waits
        self._retry_if = retry_if
        self._sleep = sleep

    @property
    def backoff_seconds(self) -> tuple[float, ...]:
        return self._backoff_seconds

    async def call[T](self, fn: Callable[[int], Awaitable[T]]) -> T:
        try:
            from tenacity import (
                AsyncRetrying,
                before_sleep_log,
                retry_if_exception,
                stop_after_attempt,
                wait_chain,
                wait_fixed,
                wait_none,
            )
        except ImportError as exc:  # pragma: no cover
            raise ImportError(
                "AsyncRetry requires the retry dependencies: pip install 'vibey[bootstrap-all]'"
            ) from exc

        waits = self._backoff_seconds
        retrying = AsyncRetrying(
            stop=stop_after_attempt(len(waits) + 1),
            wait=wait_chain(*(wait_fixed(wait) for wait in waits)) if waits else wait_none(),
            retry=retry_if_exception(self._retry_if),
            sleep=self._sleep,
            before_sleep=before_sleep_log(
                logging.getLogger(f"{__name__}.{self._operation}"), logging.WARNING
            ),
            reraise=True,
        )
        attempt = 0

        async def attempt_once() -> T:
            nonlocal attempt
            attempt += 1
            return await fn(attempt)

        return await retrying(attempt_once)
