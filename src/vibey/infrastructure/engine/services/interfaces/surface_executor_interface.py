# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Running one surface request."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.contracts.surface_request import SurfaceRequest
    from vibey.infrastructure.engine.models.operation_outcome import OperationOutcome


@runtime_checkable
class SurfaceExecutorInterface(Protocol):
    async def execute(self, request: SurfaceRequest) -> OperationOutcome:
        """Run ``request`` and say exactly what happened."""
        ...
