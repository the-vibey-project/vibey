# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Everything a project repository does, for the surfaces that create and list projects."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.project_record import ProjectRecord
    from vibey.domain.engine.models.phase import Phase


@runtime_checkable
class ProjectRepositoryInterface(Protocol):
    async def create(
        self, name: str, repo_path: Path, *, max_cycles: int, config: Mapping[str, object]
    ) -> ProjectRecord:
        """Insert a project in `intake`; `CheckoutHeld` when a live project holds the path."""
        ...

    async def get(self, project_id: UUID) -> ProjectRecord | None: ...

    async def get_latest(self) -> ProjectRecord | None: ...

    async def list_all(self) -> tuple[ProjectRecord, ...]:
        """Every project, newest first."""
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
        """Compare-and-set the phase and ledger the move; `ValueError` when not in `expected`.

        A project already in `to` (at `cycle`, when named) is a replayed move: it is
        returned as it stands and nothing is ledgered."""
        ...
