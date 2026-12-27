# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `EngineHealthChangedDraftBuilder` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from datetime import datetime

    from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
    from vibey.domain.engine.models.phase import Phase
    from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase
    from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft


@runtime_checkable
class EngineHealthChangedDraftBuilderInterface(Protocol):
    """Decides whether an engine health write is a transition, and drafts its event."""

    def state_of(self, record: EngineHealthRecord) -> dict[str, object]:
        """The tracked values of one side, as the event carries them."""
        ...

    def changed(
        self, before: EngineHealthRecord | None, after: EngineHealthRecord
    ) -> tuple[str, ...]:
        """The tracked fields that differ; every one of them when there was no row."""
        ...

    def build(
        self,
        *,
        before: EngineHealthRecord | None,
        after: EngineHealthRecord,
        cycle: int,
        phase: Phase | UnrecognizedPhase,
        produced_at: datetime,
    ) -> LedgerEventDraft:
        """The `EngineHealthChanged` draft for one transition."""
        ...
