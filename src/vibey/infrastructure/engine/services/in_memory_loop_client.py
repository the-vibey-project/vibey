# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory implementation of the loop client (ADR-0046 §3)."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import timedelta
from uuid import UUID

from vibey.application.engine.models.engine_queue_saturated import EngineQueueSaturated
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.domain.engine.contracts.route_request import RouteRequest
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.run_accepted import RunAccepted
from vibey.domain.engine.models.run_control import RunControl
from vibey.domain.engine.models.run_progress import RunProgress
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_routed import RunRouted
from vibey.infrastructure.engine.services.interfaces.in_memory_loop_client_interface import (
    InMemoryLoopClientInterface,
)


class InMemoryLoopClient(InMemoryLoopClientInterface):
    """Scripted route replies per loop and results per run id. A run with no scripted result
    is one no seat accepted."""

    def __init__(
        self,
        *,
        clock: ClockInterface,
        routes: Mapping[Loop, RunRouted | None] | None = None,
        results: Mapping[UUID, RunResult] | None = None,
        accepted: Mapping[UUID, RunAccepted] | None = None,
        probe_answers: Mapping[Loop, RunResult | BaseException] | None = None,
    ) -> None:
        self._clock = clock
        self._routes = dict(routes or {})
        self._results = dict(results or {})
        self._accepted = dict(accepted or {})
        self._probe_answers = dict(probe_answers or {})
        self.probes: list[tuple[Loop, tuple[str, ...], str, timedelta, str | None]] = []
        self.started = False
        self.requests: list[RouteRequest] = []
        self.submitted: list[RunRequest] = []
        self.controls: list[tuple[Loop, RunControl]] = []

    async def start(self) -> None:
        self.started = True

    async def stop(self) -> None:
        self.started = False

    async def route(self, request: RouteRequest, *, wait: timedelta) -> RunRouted | None:
        self.requests.append(request)
        reply = self._routes.get(request.loop_id)
        return None if reply is None else replace(reply, route_id=request.route_id)

    async def submit_and_wait(
        self,
        request: RunRequest,
        *,
        accept_wait: timedelta,
        run_wait: timedelta,
        on_progress: Callable[[RunProgress], None] | None = None,
        on_accepted: Callable[[RunAccepted], None] | None = None,
    ) -> RunResult:
        self.submitted.append(request)
        acceptance = self._accepted.get(request.run_id)
        if acceptance is not None and on_accepted is not None:
            on_accepted(acceptance)
        result = self._results.get(request.run_id)
        if result is None:
            raise EngineQueueSaturated(
                self._clock.now() + accept_wait, f"no scripted result for run {request.run_id}"
            )
        return result

    async def probe(
        self,
        loop_id: Loop,
        args: tuple[str, ...],
        *,
        cwd: str,
        timeout: timedelta,
        engine_id: str | None = None,
    ) -> RunResult | None:
        """The scripted answer for the loop, raised when it is an exception; no script is a
        silent router."""
        self.probes.append((loop_id, args, cwd, timeout, engine_id))
        answer = self._probe_answers.get(loop_id)
        if isinstance(answer, BaseException):
            raise answer
        return answer

    async def submit(self, request: RunRequest) -> str:
        self.submitted.append(request)
        return str(request.run_id)

    async def publish_control(self, loop_id: Loop, control: RunControl) -> None:
        self.controls.append((loop_id, control))
