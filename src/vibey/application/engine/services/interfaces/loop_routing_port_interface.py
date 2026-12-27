# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from datetime import timedelta

    from vibey.domain.engine.contracts.route_request import RouteRequest
    from vibey.domain.engine.models.run_routed import RunRouted


@runtime_checkable
class LoopRoutingPortInterface(Protocol):
    """The outer layer's route call over the bus (ADR-0046 §3): publish one `RouteRequest`
    to its loop's intake queue and await that loop's `RunRouted`, for at most `wait`.
    None means no router answered in time -- the caller defers (busy, never a paid
    fallback, ADR-0046 §5)."""

    async def route(self, request: RouteRequest, *, wait: timedelta) -> RunRouted | None:
        """Publish `request` and await its loop's reply for at most `wait`."""
        ...
