# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A loop's router consumes its intake exclusively and routes each job once (#580)."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from structlog.testing import capture_logs

from tests.fakes.loops import (
    FakeLoopRouter,
    InMemoryLoopCursorStore,
    InMemoryLoopMeasurementLog,
    InMemoryRouteStore,
)
from vibey.domain.engine.contracts.route_request import RouteRequest
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.loop_instance_refused import LoopInstanceRefused
from vibey.domain.engine.models.measurement_subject import MeasurementSubject
from vibey.domain.engine.models.model_declaration import ModelDeclaration
from vibey.domain.engine.models.residency import Residency
from vibey.domain.engine.models.route_candidate import RouteCandidate
from vibey.domain.engine.models.route_status import RouteStatus
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.services.loop_config import LoopConfig
from vibey.domain.engine.services.residency_policy import ResidencyPolicy
from vibey.domain.engine.services.run_protocol_codec import RunProtocolCodec
from vibey.domain.engine.services.run_queue_names import RunQueueNames
from vibey.domain.engine.services.seat_chooser import SeatChooser
from vibey.infrastructure.bootstrap.models.amqp_error import AmqpError
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.services.interfaces.loop_router_interface import (
    LoopRouterInterface,
)
from vibey.infrastructure.engine.services.loop_router import LoopRouter
from vibey.infrastructure.engine.services.seat_backlog import SeatBacklog

NOW = datetime(2026, 9, 22, 12, 0, tzinfo=UTC)
REPLIES = "caller.replies"
PROJECT = uuid4()
SOVEREIGN = Loop.SOVEREIGNLOOP
PAID = Loop.PAIDLOOP
SOVEREIGN_SEATS = {"gpt-oss-20b": "gpt-oss:20b", "qwen3-coder-30b": "qwen3-coder:30b"}
DECLARATIONS = (
    ModelDeclaration(name="gpt-oss:20b", context_window=131072),
    ModelDeclaration(name="qwen3-coder:30b", context_window=32768),
)
PAID_SEATS = {"claudeloop": "claudeloop", "codexloop": "codexloop"}


class _Clock:
    def now(self) -> datetime:
        return NOW


@dataclass
class _Rig:
    amqp: InMemoryAmqpClient
    router: LoopRouter
    routes: InMemoryRouteStore
    cursors: InMemoryLoopCursorStore
    backlog: SeatBacklog
    measurements: InMemoryLoopMeasurementLog
    names: RunQueueNames
    codec: RunProtocolCodec


def _router(
    amqp: InMemoryAmqpClient,
    *,
    loop_id: Loop = SOVEREIGN,
    seats: dict[str, str] | None = None,
    default_adapter: str | None = None,
    routes: InMemoryRouteStore | None = None,
    cursors: InMemoryLoopCursorStore | None = None,
    backlog: SeatBacklog | None = None,
    measurements: InMemoryLoopMeasurementLog | None = None,
) -> LoopRouter:
    sovereign = loop_id is SOVEREIGN
    return LoopRouter(
        loop_id=loop_id,
        amqp=amqp,
        names=RunQueueNames(),
        codec=RunProtocolCodec(),
        config=LoopConfig(),
        seats=seats if seats is not None else (SOVEREIGN_SEATS if sovereign else PAID_SEATS),
        adapters=frozenset(
            {"sovereignloop", "opencode"}
            if sovereign
            else {"claudeloop", "codexloop", "cursorloop"}
        ),
        default_adapter=default_adapter or ("sovereignloop" if sovereign else "claudeloop"),
        routes=routes or InMemoryRouteStore(),
        cursors=cursors or InMemoryLoopCursorStore(),
        chooser=SeatChooser(),
        residency=ResidencyPolicy(),
        declarations=DECLARATIONS if sovereign else (),
        default_model="gpt-oss:20b" if sovereign else None,
        resident_model=lambda: "gpt-oss:20b" if sovereign else None,
        backlog=backlog or SeatBacklog(),
        measurements=measurements or InMemoryLoopMeasurementLog(),
        clock=_Clock(),
    )


async def _rig(loop_id: Loop = SOVEREIGN, *, seats: dict[str, str] | None = None) -> _Rig:
    amqp = InMemoryAmqpClient()
    await amqp.connect()
    await amqp.declare_queue(REPLIES)
    routes, cursors = InMemoryRouteStore(), InMemoryLoopCursorStore()
    backlog, measurements = SeatBacklog(), InMemoryLoopMeasurementLog()
    router = _router(
        amqp,
        loop_id=loop_id,
        seats=seats,
        routes=routes,
        cursors=cursors,
        backlog=backlog,
        measurements=measurements,
    )
    await router.start()
    return _Rig(
        amqp, router, routes, cursors, backlog, measurements, RunQueueNames(), RunProtocolCodec()
    )


def _request(
    loop_id: Loop = SOVEREIGN,
    *,
    candidates: Sequence[tuple[str, int]] = (("sovereignloop", 1),),
    pin: str | None = None,
    model_pin: str | None = None,
    min_context: int | None = None,
    route_id: UUID | None = None,
) -> RouteRequest:
    return RouteRequest(
        route_id=route_id or uuid4(),
        loop_id=loop_id,
        project_id=PROJECT,
        candidates=tuple(RouteCandidate(e, w) for e, w in candidates),
        pin=pin,
        model_pin=model_pin,
        min_context=min_context,
        requested_at=NOW,
        caller="test",
    )


async def _send(rig: _Rig, body: bytes, *, reply_to: str | None = REPLIES) -> None:
    await rig.amqp.publish(
        rig.names.runs_exchange(),
        rig.names.intake_key(SOVEREIGN),
        body,
        AmqpProperties(reply_to=reply_to, message_id=str(uuid4())),
    )


async def test_start_declares_the_topology_and_consumes_the_intake_exclusively() -> None:
    rig = await _rig()
    names = rig.names
    for queue, key in [
        (names.intake_queue(SOVEREIGN), names.intake_key(SOVEREIGN)),
        *[
            (names.seat_queue(SOVEREIGN, seat), names.seat_key(SOVEREIGN, seat))
            for seat in SOVEREIGN_SEATS
        ],
    ]:
        arguments = names.queue_arguments(
            dead_key=key, delivery_limit=3, consumer_timeout_seconds=21600
        )
        assert await rig.amqp.declare_queue(queue, arguments=arguments) == queue
    for dead in [
        names.intake_dead_queue(SOVEREIGN),
        *[names.seat_dead_queue(SOVEREIGN, seat) for seat in SOVEREIGN_SEATS],
    ]:
        await rig.amqp.declare_queue(dead, arguments={"x-queue-type": "quorum"})
    await rig.amqp.declare_queue(names.probe_queue(SOVEREIGN))
    with pytest.raises(AmqpError, match="^PRECONDITION_FAILED"):
        await rig.amqp.declare_exchange(names.control_exchange(), "direct")
    with pytest.raises(LoopInstanceRefused, match="runs a single instance per model$"):
        await _router(rig.amqp).start()


async def test_stop_cancels_the_intake_consumer() -> None:
    rig = await _rig()
    await rig.router.stop()
    await rig.router.stop()
    await _send(rig, rig.codec.to_bytes(_request()))
    assert await rig.amqp.queue_depth(rig.names.intake_queue(SOVEREIGN)) == 1


async def test_a_candidate_outside_the_loop_is_unroutable() -> None:
    rig = await _rig()
    routed = await rig.router.route(_request(candidates=(("claudeloop", 1),)))
    assert routed.status is RouteStatus.UNROUTABLE
    assert routed.reason == "engine claudeloop is not an adapter of sovereignloop"
    assert rig.routes.get(routed.route_id) == routed
    assert rig.cursors.saves == []
    assert rig.measurements.records[0].outcome == "unroutable"


async def test_sovereign_routes_to_the_resident_models_seat() -> None:
    rig = await _rig()
    routed = await rig.router.route(_request())
    assert (routed.status, routed.engine_id, routed.seat) == (
        RouteStatus.ROUTED,
        "sovereignloop",
        "gpt-oss-20b",
    )
    assert (routed.model, routed.switched, routed.reason) == ("gpt-oss:20b", False, "resident")
    assert [project for project, _ in rig.cursors.saves] == [PROJECT]


async def test_a_model_pin_switches_to_its_declared_seat() -> None:
    rig = await _rig()
    routed = await rig.router.route(_request(model_pin="qwen3-coder:30b"))
    assert (routed.seat, routed.switched) == ("qwen3-coder-30b", True)


async def test_no_model_that_can_carry_the_job_is_unroutable() -> None:
    rig = await _rig()
    routed = await rig.router.route(_request(min_context=200000))
    assert routed.reason == Residency.UNROUTABLE_NO_MODEL


async def test_a_model_whose_seat_is_not_declared_is_unroutable() -> None:
    rig = await _rig(seats={"gpt-oss-20b": "gpt-oss:20b"})
    routed = await rig.router.route(_request(model_pin="qwen3-coder:30b"))
    assert routed.reason == "seat qwen3-coder-30b is not declared by sovereignloop"


async def test_paid_rotation_alternates_and_advances_the_cursor_once_per_route() -> None:
    rig = await _rig(PAID)
    both = (("claudeloop", 1), ("codexloop", 1))
    first = await rig.router.route(_request(PAID, candidates=both))
    second = await rig.router.route(_request(PAID, candidates=both))
    assert (first.engine_id, second.engine_id) == ("claudeloop", "codexloop")
    assert (first.model, len(rig.cursors.saves)) == (None, 2)


async def test_a_repeated_route_id_neither_reroutes_nor_advances() -> None:
    rig = await _rig()
    request = _request()
    assert await rig.router.route(request) == await rig.router.route(request)
    assert rig.routes.created == [request.route_id]
    assert len(rig.cursors.saves) == 1


async def test_a_paid_candidate_without_a_declared_seat_is_skipped() -> None:
    rig = await _rig(PAID, seats={"claudeloop": "claudeloop"})
    both = (("codexloop", 1), ("claudeloop", 1))
    for _ in range(2):
        routed = await rig.router.route(_request(PAID, candidates=both))
        assert routed.engine_id == "claudeloop"


async def test_a_pinned_adapter_without_a_declared_seat_is_unroutable() -> None:
    rig = await _rig(PAID)
    request = _request(PAID, candidates=(("cursorloop", 1),), pin="cursorloop")
    routed = await rig.router.route(request)
    assert routed.reason == "seat cursorloop is not declared by paidloop"


async def test_a_pin_the_caller_did_not_offer_is_refused_with_the_choosers_reason() -> None:
    rig = await _rig(PAID)
    routed = await rig.router.route(_request(PAID, candidates=(), pin="cursorloop"))
    assert routed.reason == "pinned engine cursorloop is not offered as a candidate"


async def test_no_positive_weight_is_unroutable_with_the_choosers_reason() -> None:
    rig = await _rig(PAID)
    routed = await rig.router.route(_request(PAID, candidates=(("claudeloop", 0),)))
    assert routed.reason == "no adapter of paidloop has positive weight"


async def test_a_route_request_on_the_intake_is_answered_and_acknowledged() -> None:
    rig = await _rig()
    request = _request()
    await _send(rig, rig.codec.to_bytes(request))
    reply = await rig.amqp.get(REPLIES)
    assert reply is not None
    assert rig.codec.from_bytes(reply.body) == rig.routes.get(request.route_id)
    assert reply.properties.correlation_id == str(request.route_id)
    assert await rig.amqp.queue_depth(rig.names.intake_queue(SOVEREIGN)) == 0


async def test_a_redelivered_route_request_resends_the_stored_route() -> None:
    rig = await _rig()
    body = rig.codec.to_bytes(_request())
    with capture_logs() as logs:
        await _send(rig, body)
        await _send(rig, body)
    replies = [await rig.amqp.get(REPLIES), await rig.amqp.get(REPLIES)]
    assert replies[0] is not None and replies[1] is not None
    assert replies[0].body == replies[1].body
    assert len(rig.cursors.saves) == 1
    assert [e for e in logs if e["event"] == "route_resent"]


async def test_a_route_request_with_nowhere_to_reply_is_still_acknowledged() -> None:
    rig = await _rig()
    await _send(rig, rig.codec.to_bytes(_request()), reply_to=None)
    assert await rig.amqp.get(REPLIES) is None
    assert await rig.amqp.queue_depth(rig.names.intake_queue(SOVEREIGN)) == 0


async def test_anything_else_on_the_intake_is_dead_lettered() -> None:
    rig = await _rig()
    stray = RunResult(uuid4(), RunStatus.EXITED, 0, None, None, NOW, "", None, None, None)
    for body in (b"not json", rig.codec.to_bytes(stray), rig.codec.to_bytes(_request(PAID))):
        await _send(rig, body)
    assert await rig.amqp.queue_depth(rig.names.intake_dead_queue(SOVEREIGN)) == 3
    assert await rig.amqp.get(REPLIES) is None


async def test_a_route_is_measured_with_its_seats_depth_and_oldest_wait() -> None:
    rig = await _rig()
    for _ in range(2):
        await rig.amqp.publish(
            rig.names.runs_exchange(),
            rig.names.seat_key(SOVEREIGN, "gpt-oss-20b"),
            b"{}",
            AmqpProperties(),
        )
    rig.backlog.forwarded("gpt-oss-20b", uuid4(), NOW - timedelta(seconds=10))
    rig.backlog.forwarded("gpt-oss-20b", uuid4(), NOW - timedelta(seconds=5))
    routed = await rig.router.route(_request())
    assert (routed.seat_depth, routed.seat_oldest_wait_seconds) == (2, 10.0)
    measured = rig.measurements.records[-1]
    assert measured.subject is MeasurementSubject.ROUTE
    assert (measured.queue_depth, measured.waited_seconds, measured.outcome) == (2, 10.0, "routed")
    assert measured.latency_ms is not None and measured.latency_ms >= 0


async def test_the_default_adapter_must_be_an_adapter() -> None:
    with pytest.raises(ValueError, match="is not an adapter of sovereignloop"):
        _router(InMemoryAmqpClient(), default_adapter="claudeloop")


async def test_the_router_and_its_fake_satisfy_the_interface() -> None:
    rig = await _rig()
    assert isinstance(rig.router, LoopRouterInterface)
    fake = FakeLoopRouter()
    assert isinstance(fake, LoopRouterInterface)
    await fake.start()
    await fake.stop()
    assert fake.started and fake.stopped
    assert (await fake.route(_request())).status is RouteStatus.UNROUTABLE
    scripted = FakeLoopRouter(engine_id="sovereignloop", seat="gpt-oss-20b", model="gpt-oss:20b")
    request = _request()
    assert (await scripted.route(request)).status is RouteStatus.ROUTED
    assert scripted.requests == [request]
