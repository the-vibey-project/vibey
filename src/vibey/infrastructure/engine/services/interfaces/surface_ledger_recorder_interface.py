# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SurfaceLedgerRecorder` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.contracts.surface_request import SurfaceRequest
    from vibey.domain.engine.models.surface_caller import SurfaceCaller
    from vibey.domain.engine.models.surface_dead_letter import SurfaceDeadLetter
    from vibey.infrastructure.engine.models.operation_outcome import OperationOutcome


@runtime_checkable
class SurfaceLedgerRecorderInterface(Protocol):
    """Each method returns whether an event was written, and never raises."""

    async def record_outcome(
        self, request: SurfaceRequest, outcome: OperationOutcome, *, instance: str
    ) -> bool: ...

    async def record_parked(self, dead: SurfaceDeadLetter, caller: SurfaceCaller) -> bool: ...

    async def record_requeued(
        self,
        *,
        surface: str,
        operation: str,
        op_id: str,
        dead_letter_id: UUID,
        new_request_id: str,
        answered_by: str,
        caller: SurfaceCaller,
    ) -> bool: ...
