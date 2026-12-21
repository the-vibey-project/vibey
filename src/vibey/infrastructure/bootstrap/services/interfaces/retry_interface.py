# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Retry` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class RetryInterface(Protocol):
    @staticmethod
    def build_retry(
        *,
        operation: str,
        retry_on: type[BaseException]
        | tuple[type[BaseException], ...]
        | Callable[[BaseException], bool],
        max_attempts: int = ...,
        wait_min_seconds: float = ...,
        wait_max_seconds: float = ...,
        counter_namespace: str | None = ...,
        reraise: bool = ...,
        rate_limit_callback: Callable[[BaseException], None] | None = ...,
    ) -> Callable[[Callable[Any, Any]], Callable[Any, Any]]:
        """Build a tenacity ``@retry`` decorator with v2 conventions baked in."""
        ...

    @staticmethod
    def retry_azure_transient(
        *,
        operation: str,
        counter_namespace: str | None = ...,
        max_attempts: int = ...,
        wait_min_seconds: float = ...,
        wait_max_seconds: float = ...,
    ) -> Callable[[Callable[Any, Any]], Callable[Any, Any]]:
        """Preset for Azure-SDK transient failures: NetworkError + RateLimitError."""
        ...

    @staticmethod
    def retry_ai_transient(
        *,
        operation: str,
        counter_namespace: str | None = ...,
        max_attempts: int = ...,
        wait_min_seconds: float = ...,
        wait_max_seconds: float = ...,
    ) -> Callable[[Callable[Any, Any]], Callable[Any, Any]]:
        """Preset for Azure OpenAI rate-limit storms — pair with ``AiUsageTracker.acquire``."""
        ...
