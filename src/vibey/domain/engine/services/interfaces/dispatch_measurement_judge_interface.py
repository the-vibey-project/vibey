# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.models.local_session import LocalSession


@runtime_checkable
class DispatchMeasurementJudgeInterface(Protocol):
    """Measures local-slot contention and judges whether a measurement is current. Pure."""

    def fingerprint(
        self, config: Any, local_slots: Mapping[EngineId, int], implementation: str
    ) -> str: ...

    def measure(
        self,
        sessions: Sequence[LocalSession],
        *,
        local_slots: Mapping[EngineId, int],
        config: Any,
        window_end: datetime,
        fingerprint: str,
    ) -> Any: ...

    def current(
        self, measurement: Any | None, *, now: datetime, fingerprint: str, max_age: timedelta
    ) -> Any | None:
        """None for a missing, mismatched, future or stale measurement."""
        ...
