# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Records nothing: a benchmark request has no project to ledger it under (#1020)."""

from __future__ import annotations

from uuid import UUID

from vibey.domain.engine.contracts.surface_request import SurfaceRequest
from vibey.domain.engine.models.surface_caller import SurfaceCaller
from vibey.domain.engine.models.surface_dead_letter import SurfaceDeadLetter
from vibey.infrastructure.engine.models.operation_outcome import OperationOutcome
from vibey.infrastructure.engine.services.interfaces.surface_benchmark_recorder_interface import (
    SurfaceBenchmarkRecorderInterface,
)


class SurfaceBenchmarkRecorder(SurfaceBenchmarkRecorderInterface):
    async def record_outcome(
        self, request: SurfaceRequest, outcome: OperationOutcome, *, instance: str
    ) -> bool:
        return False

    async def record_parked(self, dead: SurfaceDeadLetter, caller: SurfaceCaller) -> bool:
        return False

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
    ) -> bool:
        return False
