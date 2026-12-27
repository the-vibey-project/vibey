# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The executor that guards an operation its backend cannot deduplicate."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.surface_executor_interface import (
    SurfaceExecutorInterface,
)

if TYPE_CHECKING:
    from vibey.domain.engine.contracts.surface_request import SurfaceRequest


@runtime_checkable
class SurfaceGuardedExecutorInterface(SurfaceExecutorInterface, Protocol):
    def digest(self, request: SurfaceRequest) -> str:
        """What one operation id is bound to: the same arguments, the same digest."""
        ...
