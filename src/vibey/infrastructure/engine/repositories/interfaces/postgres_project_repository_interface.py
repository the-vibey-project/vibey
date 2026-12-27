# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresProjectRepository` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.project_record import ProjectRecord
    from vibey.domain.engine.models.phase import Phase


@runtime_checkable
class PostgresProjectRepositoryInterface(Protocol):
    async def create(
        self, name: str, repo_path: Path, *, max_cycles: int, config: Mapping[str, object]
    ) -> ProjectRecord:
        """Insert a project in `intake` at `repo_path`, resolved to an absolute path."""
        ...

    async def get(self, project_id: UUID) -> ProjectRecord | None: ...

    async def get_latest(self) -> ProjectRecord | None:
        """The newest project, what a command given no `PROJECT_ID` acts on: `created_at` descending, then id, the order `list_all` lists in, so a tie has one answer."""
        ...

    async def list_all(self) -> tuple[ProjectRecord, ...]:
        """Every project, newest first: `created_at` descending, then id, so two projects created in one instant still come back in one order every time."""
        ...

    async def transition(
        self,
        project_id: UUID,
        *,
        expected: Phase,
        to: Phase,
        cycle: int | None = ...,
        guard: str | None = ...,
    ) -> ProjectRecord:
        """Compare-and-set the phase and ledger the move in ONE transaction."""
        ...

    async def transition_on(
        self,
        conn: Any,
        project_id: UUID,
        *,
        expected: Phase,
        to: Phase,
        cycle: int | None = ...,
        guard: str | None = ...,
        attribution: Mapping[str, object] | None = ...,
    ) -> ProjectRecord:
        """The compare-and-set and its `PhaseTransitioned`, on the caller's connection and inside the caller's transaction: `transition` wraps it in its own, and a store whose move is one part of a larger change (`vibey abandon`) runs it in that change's, so the move, its event and the rest commit or roll back together. Announcing the move is the caller's, once its transaction has committed."""
        ...

    async def announce(self, settled: ProjectRecord, *, expected: Phase) -> None:
        """Tells the configured notification sink a committed move landed. Delivery never undoes the move: a failure is logged, never raised."""
        ...
