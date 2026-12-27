# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The loop router seam. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.contracts.route_request import RouteRequest
    from vibey.domain.engine.models.run_routed import RunRouted


@runtime_checkable
class LoopRouterInterface(Protocol):
    """One loop's router (ADR-0046 §3)."""

    async def start(self) -> None:
        """Declare the topology and consume the intake; raise LoopInstanceRefused when
        another router already consumes it."""
        ...

    async def stop(self) -> None:
        """Cancel the intake consumer."""
        ...

    async def route(self, request: RouteRequest) -> RunRouted:
        """Choose the seat for a request, store the route once and return it."""
        ...
