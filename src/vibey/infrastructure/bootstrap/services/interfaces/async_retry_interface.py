# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AsyncRetry` offers: interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Protocol, runtime_checkable


@runtime_checkable
class AsyncRetryInterface(Protocol):
    @property
    def backoff_seconds(self) -> tuple[float, ...]:
        """The waits between attempts; one more attempt is made than there are waits."""
        ...

    async def call[T](self, fn: Callable[[int], Awaitable[T]]) -> T:
        """Await ``fn(attempt)``, counting from 1, until it returns or may not be retried."""
        ...
