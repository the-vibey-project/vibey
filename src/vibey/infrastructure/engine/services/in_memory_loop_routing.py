# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory implementation of the loop routing port (ADR-0046 §3)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from datetime import timedelta

from vibey.application.engine.services.interfaces.loop_routing_port_interface import (
    LoopRoutingPortInterface,
)
from vibey.domain.engine.contracts.route_request import RouteRequest
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.run_routed import RunRouted
from vibey.infrastructure.engine.services.interfaces.in_memory_loop_routing_interface import (
    InMemoryLoopRoutingInterface,
)


class InMemoryLoopRouting(InMemoryLoopRoutingInterface, LoopRoutingPortInterface):
    """Each loop answers the reply it was scripted, rebound to the request's `route_id` as a
    router's reply correlates to its request. A loop with no scripted reply, or scripted
    None, answers None: no router answered."""

    def __init__(self, replies: Mapping[Loop, RunRouted | None]) -> None:
        self._replies = dict(replies)
        self.requests: list[RouteRequest] = []
        self.waits: list[timedelta] = []

    async def route(self, request: RouteRequest, *, wait: timedelta) -> RunRouted | None:
        self.requests.append(request)
        self.waits.append(wait)
        reply = self._replies.get(request.loop_id)
        if reply is None:
            return None
        return replace(reply, route_id=request.route_id)
