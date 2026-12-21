# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Tailer` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.engine_event import EngineEvent
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.models.phase import Phase
    from vibey.domain.engine.models.provenance import Provenance
    from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft


@runtime_checkable
class TailerInterface(Protocol):
    @staticmethod
    def translate_event(
        event: EngineEvent,
        *,
        project_id: UUID,
        cycle: int,
        phase: Phase,
        engine_id: EngineId | None,
        job_id: UUID | None,
        correlation_id: UUID,
        causation_id: UUID | None = ...,
        provenance: Provenance = ...,
    ) -> LedgerEventDraft | None:
        """Translate an EngineEvent to a LedgerEventDraft, or None if the event kind is unrecognized."""
        ...

    @staticmethod
    async def translate_run_iter(
        events: AsyncIterator[EngineEvent],
        *,
        project_id: UUID,
        cycle: int,
        phase: Phase,
        engine_id: EngineId | None,
        job_id: UUID | None,
        correlation_id: UUID,
    ) -> AsyncIterator[LedgerEventDraft]:
        """Translate a stream of EngineEvents to LedgerEventDrafts, skipping unrecognized event kinds gracefully."""
        ...
