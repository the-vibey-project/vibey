# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.reap_thresholds import ReapThresholds


@runtime_checkable
class QueueReapConfigInterface(Protocol):
    """`[queue.reap]` (ADR-0056)."""

    enabled: bool

    interval_seconds: int

    dead_letter_peek_limit: int

    def thresholds(self) -> ReapThresholds: ...

    def broker_policy(self) -> Any: ...
