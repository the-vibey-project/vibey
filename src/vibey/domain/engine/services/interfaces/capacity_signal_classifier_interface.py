# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts behind failover and handback (ADR-0070).

Mirrors `vibey/domain/failover.py` (ADR-0016). Interfaces declare; they never consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.engine_capacity import EngineCapacity


@runtime_checkable
class CapacitySignalClassifierInterface(Protocol):
    """Maps a Claude Code `StopFailure` error type onto a capacity state."""

    def classify(self, error: str, detail: str = ...) -> EngineCapacity.CapacityState: ...
