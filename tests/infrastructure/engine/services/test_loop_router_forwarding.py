# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The router forwards a run to its stored route's or pinned seat, unchanged (#581)."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from tests.fakes.loops import (
    InMemoryLoopCursorStore,
    InMemoryLoopMeasurementLog,
    InMemoryRouteStore,
)
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.model_declaration import ModelDeclaration
from vibey.domain.engine.models.route_status import RouteStatus
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_routed import RunRouted
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.services.loop_config import LoopConfig
from vibey.domain.engine.services.residency_policy import ResidencyPolicy
from vibey.domain.engine.services.run_protocol_codec import RunProtocolCodec
from vibey.domain.engine.services.run_queue_names import RunQueueNames
from vibey.domain.engine.services.seat_chooser import SeatChooser
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.services.loop_router import LoopRouter
from vibey.infrastructure.engine.services.seat_backlog import SeatBacklog

NOW = datetime(2026, 9, 22, 12, 0, tzinfo=UTC)
REPLIES = "caller.replies"
SOVEREIGN = Loop.SOVEREIGNLOOP
PAID = Loop.PAIDLOOP
NAMES = RunQueueNames()
CODEC = RunProtocolCodec()


class _Clock:
    def now(self) -> datetime:
        return NOW


@dataclass
class _Rig:
    amqp: InMemoryAmqpClient
    loop_id: Loop
    routes: InMemoryRouteStore
    cursors: InMemoryLoopCursorStore
    backlog: SeatBacklog


async def _rig(loop_id: Loop = SOVEREIGN) -> _Rig:
    amqp = InMemoryAmqpClient()
    await amqp.connect()
    await amqp.declare_queue(REPLIES)
    routes, cursors, backlog = InMemoryRouteStore(), InMemoryLoopCursorStore(), SeatBacklog()
    sovereign = loop_id is SOVEREIGN
    router = LoopRouter(
        loop_id=loop_id,
        amqp=amqp,
        names=NAMES,
        codec=CODEC,
        config=LoopConfig(),
        seats=(
            {"gpt-oss-20b": "gpt-oss:20b", "qwen3-coder-30b": "qwen3-coder:30b"}
            if sovereign
            else {"claudeloop": "claudeloop", "codexloop": "codexloop"}
        ),
        adapters=frozenset(
            {"sovereignloop", "opencode"}
            if sovereign
            else {"claudeloop", "codexloop", "cursorloop"}
        ),
        default_adapter="sovereignloop" if sovereign else "claudeloop",
        routes=routes,
        cursors=cursors,
        chooser=SeatChooser(),
        residency=ResidencyPolicy(),
        declarations=(
            (
                ModelDeclaration(name="gpt-oss:20b", context_window=131072),
                ModelDeclaration(name="qwen3-coder:30b", context_window=32768),
            )
            if sovereign
            else ()
        ),
        default_model="gpt-oss:20b" if sovereign else None,
        resident_model=lambda: "gpt-oss:20b" if sovereign else None,
        backlog=backlog,
        measurements=InMemoryLoopMeasurementLog(),
        clock=_Clock(),
    )
    await router.start()
    return _Rig(amqp, loop_id, routes, cursors, backlog)


def _run_request(
    loop_id: Loop = SOVEREIGN,
    *,
    route_id: UUID | None = None,
    engine_id: str = "sovereignloop",
    model_pin: str | None = None,
    run_id: UUID | None = None,
) -> RunRequest:
    return RunRequest(
        run_id=run_id or uuid4(),
        loop_id=loop_id,
        engine_id=engine_id,
        route_id=route_id,
        model_pin=model_pin,
        purpose=RunPurpose.RUN,
        args=("run", "plan.md"),
        cwd="/work/repo",
        run_dir=None,
        supersedes=None,
        deadline_seconds=60,
        start_by=NOW + timedelta(minutes=5),
        capture_output=False,
        requested_at=NOW,
        caller="w1",
    )


def _store_route(rig: _Rig, route_id: UUID) -> None:
    rig.routes.create_once(
        RunRouted(
            route_id=route_id,
            loop_id=SOVEREIGN,
            status=RouteStatus.ROUTED,
            engine_id="sovereignloop",
            seat="qwen3-coder-30b",
            model="qwen3-coder:30b",
            switched=True,
            reason="",
            routed_at=NOW,
            route_ms=0.0,
            seat_depth=0,
            seat_oldest_wait_seconds=None,
        )
    )


async def _send(rig: _Rig, request: RunRequest, *, reply_to: str | None = REPLIES) -> None:
    await rig.amqp.publish(
        NAMES.runs_exchange(),
        NAMES.intake_key(rig.loop_id),
        CODEC.to_bytes(request),
        AmqpProperties(reply_to=reply_to, message_id=str(request.run_id)),
    )


async def _depth(rig: _Rig, seat: str) -> int:
    return await rig.amqp.queue_depth(NAMES.seat_queue(rig.loop_id, seat)) or 0


async def test_a_routed_request_forwards_to_its_stored_seat_unchanged() -> None:
    rig = await _rig()
    route_id = uuid4()
    _store_route(rig, route_id)
    request = _run_request(route_id=route_id)
    await _send(rig, request)
    forwarded = await rig.amqp.get(NAMES.seat_queue(SOVEREIGN, "qwen3-coder-30b"))
    assert forwarded is not None
    assert forwarded.body == CODEC.to_bytes(request)
    assert forwarded.properties.message_id == str(request.run_id)
    assert forwarded.properties.reply_to == REPLIES
    assert await rig.amqp.queue_depth(NAMES.intake_queue(SOVEREIGN)) == 0
    assert rig.backlog.pending("qwen3-coder-30b") == 1


async def test_a_pinned_request_resolves_its_own_seat_without_touching_cursors() -> None:
    rig = await _rig()
    await _send(rig, _run_request(model_pin="qwen3-coder:30b"))
    assert await _depth(rig, "qwen3-coder-30b") == 1
    assert rig.cursors.saves == []


async def test_a_paid_pinned_request_resolves_to_its_engine_seat() -> None:
    rig = await _rig(PAID)
    await _send(rig, _run_request(PAID, engine_id="codexloop"))
    assert await _depth(rig, "codexloop") == 1


async def test_a_route_id_naming_nothing_stored_falls_back_to_the_pin() -> None:
    rig = await _rig()
    await _send(rig, _run_request(route_id=uuid4()))
    assert await _depth(rig, "gpt-oss-20b") == 1


async def test_a_route_whose_engine_no_longer_matches_falls_back_to_the_pin() -> None:
    rig = await _rig()
    route_id = uuid4()
    _store_route(rig, route_id)
    await _send(rig, _run_request(route_id=route_id, engine_id="opencode"))
    assert await _depth(rig, "gpt-oss-20b") == 1
    assert await _depth(rig, "qwen3-coder-30b") == 0


async def _assert_unroutable(rig: _Rig, request: RunRequest) -> None:
    await _send(rig, request)
    reply = await rig.amqp.get(REPLIES)
    assert reply is not None
    result = CODEC.from_bytes(reply.body)
    assert isinstance(result, RunResult)
    assert (result.status, result.run_id) == (RunStatus.UNROUTABLE, request.run_id)
    assert result.detail == (
        f"no route or pinned seat for run {request.run_id} on {rig.loop_id.value}"
    )
    assert await rig.amqp.queue_depth(NAMES.intake_queue(rig.loop_id)) == 0
    assert await rig.amqp.queue_depth(NAMES.intake_dead_queue(rig.loop_id)) == 0


async def test_an_unroutable_pin_is_answered_unroutable() -> None:
    rig = await _rig()
    await _assert_unroutable(rig, _run_request(model_pin="undeclared-model:1b"))
    assert await _depth(rig, "gpt-oss-20b") == 0


async def test_a_pin_outside_the_loops_adapters_is_answered_unroutable() -> None:
    await _assert_unroutable(await _rig(), _run_request(engine_id="claudeloop"))


async def test_a_pinned_adapter_without_a_seat_is_answered_unroutable() -> None:
    rig = await _rig(PAID)
    await _assert_unroutable(rig, _run_request(PAID, engine_id="cursorloop"))


async def test_an_unroutable_pin_with_no_reply_to_is_still_acknowledged() -> None:
    rig = await _rig()
    await _send(rig, _run_request(engine_id="claudeloop"), reply_to=None)
    assert await rig.amqp.get(REPLIES) is None
    assert await rig.amqp.queue_depth(NAMES.intake_queue(SOVEREIGN)) == 0


async def test_forwarding_records_the_backlog_and_keeps_the_first_seen_time() -> None:
    rig = await _rig()
    request = _run_request()
    await _send(rig, request)
    await _send(rig, request)
    assert rig.backlog.pending("gpt-oss-20b") == 1
    assert rig.backlog.oldest_wait_seconds("gpt-oss-20b", NOW) == 0.0


async def test_a_run_request_for_the_other_loop_is_dead_lettered() -> None:
    rig = await _rig()
    await _send(rig, _run_request(PAID, engine_id="codexloop"))
    assert await rig.amqp.queue_depth(NAMES.intake_dead_queue(SOVEREIGN)) == 1
