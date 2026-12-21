# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.models.phase_timeline import PhaseTimeline


@runtime_checkable
class PhaseTimingProjectionInterface(Protocol):
    """Derives the phase timeline from one project's ledger events. Pure:
    no clock is read, so an open visit stays open rather than being timed
    against "now" -- a caller that wants elapsed time supplies its own now."""

    def project(self, events: Sequence[LedgerEvent]) -> PhaseTimeline:
        """The timeline, with ``seq`` -- never ``produced_at`` -- as the order."""
        ...
