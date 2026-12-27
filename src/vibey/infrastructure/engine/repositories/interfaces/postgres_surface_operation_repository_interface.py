# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresSurfaceOperationRepository` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.surface_operation_record import (
        SurfaceOperationRecord,
    )
    from vibey.infrastructure.engine.models.surface_operation_state import (
        SurfaceOperationState,
    )


@runtime_checkable
class PostgresSurfaceOperationRepositoryInterface(Protocol):
    async def get(self, surface: str, op_id: str) -> SurfaceOperationRecord | None: ...

    async def start(
        self,
        *,
        surface: str,
        op_id: str,
        operation: str,
        request_digest: str,
        request_id: str,
        instance: str,
    ) -> bool:
        """Record the intent; False when another delivery got there first."""
        ...

    async def restart(self, *, surface: str, op_id: str, request_id: str, instance: str) -> bool:
        """Start a failed or parked operation again; False for any other."""
        ...

    async def finish(
        self,
        *,
        surface: str,
        op_id: str,
        state: SurfaceOperationState,
        result: object = None,
        detail: str = "",
        expected: SurfaceOperationState | None = None,
    ) -> bool:
        """Record how it ended; False when there is no such operation, or when it is
        not in the `expected` state."""
        ...
