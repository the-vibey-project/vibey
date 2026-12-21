# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.engine_capacity import EngineCapacity
    from vibey.domain.engine.models.failover_plan import FailoverPlan
    from vibey.domain.engine.models.failover_record import FailoverRecord
    from vibey.domain.engine.models.failover_settings import FailoverSettings


@runtime_checkable
class FailoverPolicyInterface(Protocol):
    """Plans failovers and reads their state from records. Pure."""

    def plan(
        self, state: EngineCapacity.CapacityState, *, now: datetime, settings: FailoverSettings
    ) -> FailoverPlan | None:
        """A failover for a capacity rejection; None for anything else or when off."""
        ...

    def status(self, records: Iterable[FailoverRecord]) -> Any:
        """The latest failover and the first successful probe recorded after it."""
        ...

    def outranks_completion(self, capacity: EngineCapacity.CapacityState) -> bool:
        """Whether this state overrides a completion claimed in the same turn."""
        ...

    def read_rows(self, rows: Sequence[Mapping[str, object]]) -> tuple[FailoverRecord, ...]:
        """Stored rows as records; unknown kinds are skipped."""
        ...
