# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresDesignLedger` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.models.design_event import DesignEvent
    from vibey.domain.engine.models.engine_id import EngineId


@runtime_checkable
class PostgresDesignLedgerInterface(Protocol):
    async def append(
        self,
        project_id: UUID,
        cycle: int,
        job_id: UUID | None,
        engine_id: EngineId | None,
        event: DesignEvent,
    ) -> None: ...

    async def all_for_project(self, project_id: UUID) -> tuple[DesignEvent, ...]:
        """The DESIGN-phase events, as the design handlers read them."""
        ...
