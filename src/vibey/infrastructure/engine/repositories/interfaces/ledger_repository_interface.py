# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LedgerRepository` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.infrastructure.engine.models.event_row_mapper import EventRowMapper
    from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
    from vibey.infrastructure.engine.repositories.interfaces.connection_event_appender_interface import (
        ConnectionEventAppenderInterface,
    )


@runtime_checkable
class LedgerRepositoryInterface(Protocol):
    @classmethod
    def event_rows(cls) -> EventRowMapper: ...

    @classmethod
    def default_event_appender(cls) -> ConnectionEventAppenderInterface: ...

    @staticmethod
    def to_drafts(events: Sequence[LedgerEvent]) -> tuple[LedgerEventDraft, ...]:
        """Round-trips persisted events back into drafts, for tests that need to re-append a fixture range."""
        ...
