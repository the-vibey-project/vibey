# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.project_record import ProjectRecord
    from vibey.domain.engine.models.phase import Phase


@runtime_checkable
class ProjectTransitionOnConnectionInterface(Protocol):
    """A guarded phase move a caller runs inside its own transaction, and the notice of
    it the caller sends once that transaction has committed."""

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
        """Compare-and-set the phase from `expected` to `to` and append its
        `PhaseTransitioned`, on `conn`. Raises `ValueError` when the project is not in
        `expected`, which rolls the caller's transaction back."""
        ...

    async def announce(self, settled: ProjectRecord, *, expected: Phase) -> None:
        """Notify a committed move. Never raises for a failed delivery."""
        ...
