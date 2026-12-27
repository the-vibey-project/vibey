# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.engine_event import EngineEvent
    from vibey.domain.engine.models.engine_id import EngineId


@runtime_checkable
class BuildLedgerInterface(Protocol):
    async def record(
        self,
        *,
        project_id: UUID,
        cycle: int,
        job_id: UUID,
        engine_id: EngineId | None,
        correlation_id: UUID,
        causation_id: UUID | None = ...,
        event: EngineEvent,
    ) -> None:
        """Append one engine event.

        ``correlation_id`` is the delivery's, derived from the project, and is
        the same for every event of the delivery. ``causation_id`` is what
        *caused* this event -- the engine run id for a tailed run -- and is
        what keeps individual runs distinguishable now that ``correlation_id``
        no longer varies. Events vibey writes on its own account (a finding it
        raised, a context packet it compiled) have no causing run and leave it
        ``None``.
        """
        ...
