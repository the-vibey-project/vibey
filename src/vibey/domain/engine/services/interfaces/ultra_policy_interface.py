# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.effort import Effort
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.models.ultra_state import UltraState
    from vibey.domain.engine.models.ultra_verdict import UltraVerdict


@runtime_checkable
class UltraPolicyInterface(Protocol):
    """Reads ULTRA's state from a ledger and decides each pass. Pure."""

    def state(self, events: Iterable[LedgerEvent]) -> UltraState:
        """The latest trusted start/stop and no-cap declaration."""
        ...

    def decide(self, state: UltraState, budget: Any) -> UltraVerdict:
        """Stop, then the brake, then a missing cap without the declaration; else continue."""
        ...

    def effort(self, state: UltraState, ladder_effort: Effort) -> Effort:
        """ULTRA while the run is active, else the ladder's effort."""
        ...

    def pass_of(self, work_item_id: str, payload: Mapping[str, object]) -> Any:
        """The pass a BUILD job's payload names; the first when it names none."""
        ...

    @staticmethod
    def phrase_matches(typed: str) -> bool:
        """Whether a person typed the no-cap phrase exactly."""
        ...

    @staticmethod
    def rate_per_hour(events: Iterable[LedgerEvent], engine_id: str | None = ...) -> float | None:
        """Measured dollars per hour, or `None` when nothing was measured."""
        ...
