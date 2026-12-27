# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Measuring a corpus (8.g); interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from datetime import datetime

    from vibey.domain.engine.models.measured_outcome import MeasuredOutcome


@runtime_checkable
class CorpusMeterInterface(Protocol):
    def now(self) -> datetime: ...

    async def record(
        self,
        corpus: str,
        operation: str,
        outcome: MeasuredOutcome,
        started_at: datetime,
        *,
        size_bytes: int | None = None,
    ) -> None:
        """Record one operation on a corpus, from `started_at` until now."""
        ...

    async def packet[T](self, corpus: str, compile_packet: Callable[[], Awaitable[T]]) -> T:
        """Compile a packet from a corpus and record how long it took, however it ends."""
        ...
