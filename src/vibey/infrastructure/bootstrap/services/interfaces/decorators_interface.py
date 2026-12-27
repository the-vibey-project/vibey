# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Decorators` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class DecoratorsInterface(Protocol):
    @staticmethod
    def traced(
        *,
        operation: str | None = ...,
        alert_on_error: str | None = ...,
        sensitive_args: tuple[str, ...] = ...,
        log_result: bool = ...,
        slow_threshold_seconds: float | None = ...,
    ) -> Callable[[Any], Any]:
        """Trace sync or async functions."""
        ...

    @staticmethod
    def traced_async(**kwargs: Any) -> Callable[[Any], Any]:
        """Alias for ``@traced``. The decorator auto-detects async."""
        ...
