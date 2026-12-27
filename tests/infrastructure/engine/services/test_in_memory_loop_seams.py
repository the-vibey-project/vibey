# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The loop seams' in-memory implementations behave as the loops would (#554)."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest

from tests.fakes.queue import make_job
from vibey.application.engine.services.interfaces.loop_routing_port_interface import (
    LoopRoutingPortInterface,
)
from vibey.application.engine.services.interfaces.routed_adapter_binder_interface import (
    RoutedAdapterBinderInterface,
)
from vibey.domain.engine.contracts.route_request import RouteRequest
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.route_candidate import RouteCandidate
from vibey.domain.engine.models.route_status import RouteStatus
from vibey.domain.engine.models.run_routed import RunRouted
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.in_memory_loop_routing import InMemoryLoopRouting
from vibey.infrastructure.engine.services.in_memory_routed_adapter_binder import (
    InMemoryRoutedAdapterBinder,
)
from vibey.infrastructure.engine.services.scripted_engine import ScriptedEngine

_NOW = datetime(2026, 9, 22, tzinfo=UTC)


def _reply() -> RunRouted:
    return RunRouted(
        route_id=uuid4(),
        loop_id=Loop.SOVEREIGNLOOP,
        status=RouteStatus.ROUTED,
        engine_id="sovereignloop",
        seat="gpt-oss-20b",
        model="gpt-oss:20b",
        switched=False,
        reason="resident",
        routed_at=_NOW,
        route_ms=1.5,
        seat_depth=0,
        seat_oldest_wait_seconds=None,
    )


def _request(loop: Loop = Loop.SOVEREIGNLOOP) -> RouteRequest:
    return RouteRequest(
        route_id=uuid4(),
        loop_id=loop,
        project_id=uuid4(),
        candidates=(RouteCandidate("sovereignloop", 1),),
        pin=None,
        model_pin=None,
        min_context=None,
        requested_at=_NOW,
        caller="w1",
    )


async def test_routing_answers_the_scripted_reply_rebound_to_the_request() -> None:
    reply, request = _reply(), _request()
    routing = InMemoryLoopRouting({Loop.SOVEREIGNLOOP: reply})

    answer = await routing.route(request, wait=timedelta(seconds=1))

    assert answer is not None
    assert answer.route_id == request.route_id
    assert answer.engine_id == reply.engine_id
    assert answer.seat == reply.seat


async def test_routing_answers_none_for_a_loop_it_was_not_scripted_for() -> None:
    routing = InMemoryLoopRouting({Loop.SOVEREIGNLOOP: None})
    wait = timedelta(seconds=1)

    assert await routing.route(_request(Loop.PAIDLOOP), wait=wait) is None
    assert await routing.route(_request(), wait=wait) is None


async def test_routing_records_every_request_and_wait() -> None:
    routing = InMemoryLoopRouting({})
    first, second = _request(), _request(Loop.PAIDLOOP)

    await routing.route(first, wait=timedelta(seconds=1))
    await routing.route(second, wait=timedelta(seconds=2))

    assert routing.requests == [first, second]
    assert routing.waits == [timedelta(seconds=1), timedelta(seconds=2)]


def test_binder_returns_the_routed_engines_adapter_and_records_the_bind(
    tmp_path: Path,
) -> None:
    adapter = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.by_engine_id()[EngineId.CLAUDELOOP],
        base_dir=tmp_path,
    )
    binder = InMemoryRoutedAdapterBinder({"sovereignloop": adapter})
    reply, job = _reply(), make_job(uuid4())

    assert binder.bind(reply, job=job) is adapter
    assert binder.binds == [(reply, job)]


def test_binder_refuses_an_engine_it_has_no_adapter_for() -> None:
    with pytest.raises(KeyError):
        InMemoryRoutedAdapterBinder({}).bind(_reply(), job=make_job(uuid4()))


def test_the_implementations_satisfy_their_ports() -> None:
    assert isinstance(InMemoryLoopRouting({}), LoopRoutingPortInterface)
    assert isinstance(InMemoryRoutedAdapterBinder({}), RoutedAdapterBinderInterface)
