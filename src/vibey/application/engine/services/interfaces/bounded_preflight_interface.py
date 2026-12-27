# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `BoundedPreflight` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.preflight_result import PreflightResult
    from vibey.application.engine.services.interfaces.engine_adapter_interface import (
        EngineAdapterInterface,
    )


@runtime_checkable
class BoundedPreflightInterface(Protocol):
    @staticmethod
    async def bounded_preflight(
        adapter: EngineAdapterInterface, *, timeout: float = ...
    ) -> PreflightResult:
        """`adapter.preflight()`, or an unchecked result naming the wait when it takes too long."""
        ...
