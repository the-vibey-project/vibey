# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresLedgerRepository` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft


@runtime_checkable
class PostgresLedgerRepositoryInterface(Protocol):
    async def append(self, draft: LedgerEventDraft) -> LedgerEvent: ...

    async def range(
        self, project_id: UUID, *, from_seq: int, to_seq: int
    ) -> tuple[LedgerEvent, ...]: ...

    async def all_for_project(self, project_id: UUID) -> tuple[LedgerEvent, ...]: ...

    async def artifacts_of_type(
        self, project_id: UUID, artifact_types: Sequence[str]
    ) -> tuple[LedgerEvent, ...]:
        """The project's `ArtifactProduced` events whose payload's `artifact_type` is one of `artifact_types`, in ledger order: a narrow read, so a caller that needs one kind of record does not load the whole log."""
        ...

    async def latest_seq(self, project_id: UUID) -> int: ...
