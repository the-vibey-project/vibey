# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Backoff` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import Protocol, runtime_checkable


@runtime_checkable
class BackoffInterface(Protocol):
    @staticmethod
    def backoff(
        attempt: int,
        *,
        base: timedelta,
        ceiling: timedelta,
        jitter_ratio: float,
        rand: Callable[[], float],
    ) -> timedelta:
        """Return ``min(ceiling, base * 2^attempt)`` scaled by jitter from ``rand``."""
        ...
