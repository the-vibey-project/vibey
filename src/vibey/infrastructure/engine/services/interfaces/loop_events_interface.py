# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LoopEvents` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.models.event_kind import EventKind


@runtime_checkable
class LoopEventsInterface(Protocol):
    @staticmethod
    def translate_event_type(engine_id: EngineId, event_type: str) -> EventKind | None:
        """Map a loop's event_type to vibey's EventKind, or None if unrecognized."""
        ...
