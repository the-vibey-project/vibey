# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `RunInputsService` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.run_inputs import RunInputs
    from vibey.domain.engine.models.input_listing import InputListing
    from vibey.domain.engine.services.interfaces.run_input_interface import RunInputInterface


@runtime_checkable
class RunInputsServiceInterface(Protocol):
    async def add(
        self, project_id: UUID, kind: Any, name: str, data: bytes
    ) -> RunInputInterface: ...

    async def listed(self, project_id: UUID) -> InputListing: ...

    async def materialize(
        self,
        project_id: UUID,
        run_id: UUID,
        worktree_path: Path,
        *,
        job_id: UUID | None = ...,
        pinned: Sequence[str] | None = ...,
    ) -> RunInputs: ...
