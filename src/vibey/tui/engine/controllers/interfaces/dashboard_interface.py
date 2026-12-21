# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Dashboard` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
    from vibey.application.engine.services.interfaces.engine_health_repository_interface import (
        EngineHealthRepositoryInterface,
    )
    from vibey.application.engine.services.interfaces.job_repository_interface import (
        JobRepositoryInterface,
    )
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.services.interfaces.job_interface import JobInterface
    from vibey.infrastructure.engine.repositories.interfaces.postgres_ledger_repository_interface import (
        PostgresLedgerRepositoryInterface,
    )
    from vibey.infrastructure.engine.repositories.interfaces.postgres_project_repository_interface import (
        PostgresProjectRepositoryInterface,
    )
    from vibey.tui.engine.models.dashboard_state import DashboardState


@runtime_checkable
class DashboardInterface(Protocol):
    @staticmethod
    def format_circuit_summary(
        circuits: Mapping[str, str] | Sequence[EngineHealthRecord],
    ) -> str: ...

    @staticmethod
    def format_queue_summary(queue: Mapping[JobInterface, int]) -> str: ...

    @staticmethod
    def format_event_row(event: LedgerEvent) -> str: ...

    @staticmethod
    async def fetch_dashboard_state(
        *,
        projects: PostgresProjectRepositoryInterface,
        jobs: JobRepositoryInterface,
        health: EngineHealthRepositoryInterface,
        ledger: PostgresLedgerRepositoryInterface,
        project_id: UUID,
    ) -> DashboardState: ...

    @staticmethod
    def build_replay_states(project: Any, events: Sequence[LedgerEvent]) -> list[DashboardState]:
        """Reconstructs state history step-by-step from ledger events."""
        ...
