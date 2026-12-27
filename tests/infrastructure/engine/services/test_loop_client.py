# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The caller side of the loop bus (vibey#585, ADR-0046 §3), over the in-memory broker: the
test plays the router and the seat by hand."""

import asyncio
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest

from vibey.application.engine.models.engine_queue_saturated import EngineQueueSaturated
from vibey.application.engine.services.interfaces.loop_routing_port_interface import (
    LoopRoutingPortInterface,
)
from vibey.domain.engine.contracts.route_request import RouteRequest
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.route_status import RouteStatus
from vibey.domain.engine.models.run_accepted import RunAccepted
from vibey.domain.engine.models.run_control import RunControl
from vibey.domain.engine.models.run_control_command import RunControlCommand
from vibey.domain.engine.models.run_progress import RunProgress
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_routed import RunRouted
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.services.run_protocol_codec import RunProtocolCodec
from vibey.domain.engine.services.run_queue_names import RunQueueNames
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)
from vibey.infrastructure.engine.services.in_memory_loop_client import InMemoryLoopClient
from vibey.infrastructure.engine.services.interfaces.loop_client_interface import (
    LoopClientInterface,
)
from vibey.infrastructure.engine.services.loop_client import LoopClient
from vibey.infrastructure.engine.services.null_app_logger import NullAppLogger

NOW = datetime(2026, 9, 22, 12, tzinfo=UTC)
LONG = timedelta(seconds=10)
SHORT = timedelta(milliseconds=50)
NAMES = RunQueueNames()
CODEC = RunProtocolCodec()


class Clock:
    def now(self) -> datetime:
        return NOW


def route_request() -> RouteRequest:
    return RouteRequest(
        route_id=uuid4(),
        loop_id=Loop.SOVEREIGNLOOP,
        project_id=None,
        candidates=(),
        pin=None,
        model_pin=None,
        min_context=None,
        requested_at=NOW,
        caller="w1",
    )


def run_request() -> RunRequest:
    return RunRequest(
        run_id=uuid4(),
        loop_id=Loop.SOVEREIGNLOOP,
        engine_id="gptossloop",
        route_id=None,
        model_pin=None,
        purpose=RunPurpose.RUN,
        args=("doctor",),
        cwd="/work",
        run_dir=None,
        supersedes=None,
        deadline_seconds=60,
        start_by=NOW,
        capture_output=False,
        requested_at=NOW,
        caller="w1",
    )


def routed(request: RouteRequest) -> RunRouted:
    return RunRouted(
        route_id=request.route_id,
        loop_id=request.loop_id,
        status=RouteStatus.ROUTED,
        engine_id="gptossloop",
        seat="gpt-oss-20b",
        model=None,
        switched=False,
        reason="resident",
        routed_at=NOW,
        route_ms=1.0,
        seat_depth=0,
        seat_oldest_wait_seconds=None,
    )


def accepted(request: RunRequest) -> RunAccepted:
    return RunAccepted(
        run_id=request.run_id,
        loop_id=request.loop_id,
        engine_id=request.engine_id,
        seat="gpt-oss-20b",
        model=None,
        instance="one",
        pid=None,
        started_at=NOW,
        queued_seconds=0.0,
    )


def result(request: RunRequest) -> RunResult:
    return RunResult(
        run_id=request.run_id,
        status=RunStatus.EXITED,
        exit_code=0,
        meta_status=None,
        started_at=NOW,
        finished_at=NOW,
        detail="",
        stdout=None,
        stderr=None,
        cached_at=None,
    )


class Loopside:
    """A client on a broker whose sovereignloop intake the test reads and answers."""

    def __init__(self, logger: NullAppLogger | None = None) -> None:
        self.amqp = InMemoryAmqpClient()
        self.client = LoopClient(
            amqp=self.amqp, names=NAMES, codec=CODEC, clock=Clock(), logger=logger
        )
        self.intake = NAMES.intake_queue(Loop.SOVEREIGNLOOP)

    async def open(self) -> "Loopside":
        await self.amqp.connect()
        await self.amqp.declare_exchange(NAMES.runs_exchange(), "direct")
        await self.amqp.declare_queue(self.intake)
        await self.amqp.bind(
            self.intake, NAMES.runs_exchange(), NAMES.intake_key(Loop.SOVEREIGNLOOP)
        )
        await self.client.start()
        return self

    async def received(self) -> AmqpDeliveryInterface:
        async with asyncio.timeout(5):
            while (delivery := await self.amqp.get(self.intake)) is None:
                await asyncio.sleep(0)
        await delivery.complete()
        return delivery

    async def answer(self, to: AmqpDeliveryInterface, *replies: object) -> None:
        for reply in replies:
            body = reply if isinstance(reply, bytes) else CODEC.to_bytes(reply)  # type: ignore[arg-type]
            assert to.properties.reply_to is not None
            await self.amqp.publish(
                "",
                to.properties.reply_to,
                body,
                AmqpProperties(correlation_id=to.properties.correlation_id),
            )


async def test_route_returns_the_correlated_reply() -> None:
    side = await Loopside().open()
    await side.client.start()  # a second start changes nothing
    request = route_request()
    call = asyncio.create_task(side.client.route(request, wait=LONG))
    delivery = await side.received()

    assert CODEC.from_bytes(delivery.body) == request
    assert delivery.properties.message_id == str(request.route_id)
    assert delivery.properties.type == "RouteRequest"
    # A message of another kind on the same correlation id is not the route's answer.
    await side.answer(delivery, RunProgress(request.route_id, 1, "noise"), routed(request))

    assert await call == routed(request)


async def test_route_times_out_with_no_reply() -> None:
    side = await Loopside().open()

    assert await side.client.route(route_request(), wait=SHORT) is None


async def test_submit_and_wait_raises_saturated_without_an_accept() -> None:
    side = await Loopside().open()
    request = run_request()

    with pytest.raises(EngineQueueSaturated) as raised:
        await side.client.submit_and_wait(request, accept_wait=SHORT, run_wait=LONG)

    assert raised.value.retry_at == NOW + SHORT
    assert raised.value.detail == (
        f"no sovereignloop seat accepted run {request.run_id} within 0.05s"
    )


@pytest.mark.parametrize("listening", [True, False])
async def test_submit_and_wait_forwards_progress_then_returns_the_result(
    listening: bool,
) -> None:
    side = await Loopside().open()
    request = run_request()
    seen: list[RunProgress] = []
    listener: Callable[[RunProgress], Any] | None = seen.append if listening else None
    call = asyncio.create_task(
        side.client.submit_and_wait(request, accept_wait=LONG, run_wait=LONG, on_progress=listener)
    )
    delivery = await side.received()
    progress = [RunProgress(request.run_id, n, f"line {n}") for n in (1, 2, 3)]

    await side.answer(delivery, progress[0], accepted(request), *progress[1:], result(request))

    assert await call == result(request)
    assert seen == (progress if listening else [])


async def test_a_run_refused_without_acceptance_returns_its_result() -> None:
    side = await Loopside().open()
    request = run_request()
    call = asyncio.create_task(
        side.client.submit_and_wait(request, accept_wait=LONG, run_wait=LONG)
    )
    refused = replace(result(request), status=RunStatus.REJECTED, exit_code=None)

    await side.answer(await side.received(), refused)

    assert await call == refused


async def test_an_accepted_run_with_no_result_ends_in_a_deadline_result() -> None:
    side = await Loopside().open()
    request = run_request()
    call = asyncio.create_task(
        side.client.submit_and_wait(request, accept_wait=LONG, run_wait=SHORT)
    )

    await side.answer(await side.received(), accepted(request))

    lost = await call
    assert lost.status is RunStatus.DEADLINE_EXCEEDED
    assert lost.finished_at == NOW
    assert lost.detail == "no result within 0.05s of acceptance"


@pytest.mark.parametrize("logger", [None, NullAppLogger()])
async def test_an_uncorrelated_or_malformed_reply_is_dropped(
    logger: NullAppLogger | None,
) -> None:
    side = await Loopside(logger).open()
    request = route_request()
    call = asyncio.create_task(side.client.route(request, wait=LONG))
    delivery = await side.received()
    assert delivery.properties.reply_to is not None
    for properties in (AmqpProperties(), AmqpProperties(correlation_id=str(uuid4()))):
        await side.amqp.publish("", delivery.properties.reply_to, b"{}", properties)

    await side.answer(delivery, b"not json", routed(request))

    assert await call == routed(request)


async def test_submit_publishes_with_no_reply_to() -> None:
    side = await Loopside().open()
    request = run_request()

    assert await side.client.submit(request) == str(request.run_id)

    delivery = await side.received()
    assert delivery.properties.reply_to is None
    assert CODEC.from_bytes(delivery.body) == request


async def test_stop_releases_every_pending_caller() -> None:
    side = await Loopside().open()
    pending_route = asyncio.create_task(side.client.route(route_request(), wait=LONG))
    await side.received()
    unaccepted = asyncio.create_task(
        side.client.submit_and_wait(run_request(), accept_wait=LONG, run_wait=LONG)
    )
    await side.received()
    request = run_request()
    running = asyncio.create_task(
        side.client.submit_and_wait(request, accept_wait=LONG, run_wait=LONG)
    )
    await side.answer(await side.received(), accepted(request))
    await asyncio.sleep(0.01)

    await side.client.stop()
    await side.client.stop()  # stopping a stopped client changes nothing

    assert await pending_route is None
    with pytest.raises(EngineQueueSaturated):
        await unaccepted
    assert (await running).status is RunStatus.DEADLINE_EXCEEDED


async def test_a_client_that_was_never_started_refuses_to_wait_for_a_reply() -> None:
    client = LoopClient(amqp=InMemoryAmqpClient(), names=NAMES, codec=CODEC, clock=Clock())

    with pytest.raises(RuntimeError, match="has not been called"):
        await client.route(route_request(), wait=SHORT)


async def test_the_in_memory_client_scripts_routes_and_results() -> None:
    route, run = route_request(), run_request()
    client = InMemoryLoopClient(
        clock=Clock(),
        routes={Loop.SOVEREIGNLOOP: routed(route_request())},
        results={run.run_id: result(run)},
    )

    await client.start()
    assert client.started
    assert await client.route(route, wait=SHORT) == routed(route)
    assert await client.route(replace(route, loop_id=Loop.PAIDLOOP), wait=SHORT) is None
    assert await client.submit_and_wait(run, accept_wait=SHORT, run_wait=SHORT) == result(run)
    other = run_request()
    with pytest.raises(EngineQueueSaturated):
        await client.submit_and_wait(other, accept_wait=SHORT, run_wait=SHORT)
    assert await client.submit(other) == str(other.run_id)
    await client.stop()

    assert not client.started
    assert client.submitted == [run, other, other]
    assert len(client.requests) == 2
    assert isinstance(client, LoopClientInterface)
    assert isinstance(client, LoopRoutingPortInterface)


async def test_the_in_memory_client_reports_a_scripted_acceptance() -> None:
    request = run_request()
    fake = InMemoryLoopClient(
        clock=Clock(),
        results={request.run_id: result(request)},
        accepted={request.run_id: accepted(request)},
    )
    seen: list[RunAccepted] = []

    await fake.submit_and_wait(request, accept_wait=SHORT, run_wait=SHORT, on_accepted=seen.append)

    assert seen == [accepted(request)]


async def test_an_acceptance_is_reported_before_the_result() -> None:
    side = await Loopside().open()
    request = run_request()
    seen: list[RunAccepted] = []
    call = asyncio.create_task(
        side.client.submit_and_wait(
            request, accept_wait=LONG, run_wait=LONG, on_accepted=seen.append
        )
    )
    delivery = await side.received()

    await side.answer(delivery, accepted(request), result(request))

    assert await call == result(request)
    assert seen == [accepted(request)]


async def test_a_control_is_published_to_its_loop_with_no_reply() -> None:
    side = await Loopside().open()
    exchange = NAMES.control_exchange()
    await side.amqp.declare_exchange(exchange, "topic")
    await side.amqp.declare_queue("controls")
    await side.amqp.bind("controls", exchange, NAMES.control_keys(Loop.SOVEREIGNLOOP)[0])
    control = RunControl(uuid4(), RunControlCommand.STOP, None, None)

    await side.client.publish_control(Loop.SOVEREIGNLOOP, control)
    fake = InMemoryLoopClient(clock=Clock())
    await fake.publish_control(Loop.SOVEREIGNLOOP, control)

    delivery = await side.amqp.get("controls")
    assert delivery is not None
    assert CODEC.from_bytes(delivery.body) == control
    assert delivery.properties.reply_to is None
    assert fake.controls == [(Loop.SOVEREIGNLOOP, control)]


async def _probed(amqp: InMemoryAmqpClient, client: LoopClient) -> list[AmqpDeliveryInterface]:
    """The probe queue, as ADR-0046 §3 declares it, collecting what arrives."""
    seen: list[AmqpDeliveryInterface] = []

    async def take(delivery: AmqpDeliveryInterface) -> None:
        seen.append(delivery)
        await delivery.complete()

    queue = NAMES.probe_queue(Loop.SOVEREIGNLOOP)
    await amqp.declare_exchange(NAMES.runs_exchange(), "direct")
    await amqp.declare_queue(queue)
    await amqp.bind(queue, NAMES.runs_exchange(), NAMES.probe_key(Loop.SOVEREIGNLOOP))
    await amqp.consume(queue, prefetch=1, handler=take)
    await client.start()
    return seen


async def _probe_client() -> tuple[InMemoryAmqpClient, LoopClient]:
    amqp = InMemoryAmqpClient()
    await amqp.connect()
    return amqp, LoopClient(amqp=amqp, names=NAMES, codec=CODEC, clock=Clock())


async def test_a_probe_goes_to_the_probe_queue_and_returns_the_loops_answer() -> None:
    amqp, client = await _probe_client()
    seen = await _probed(amqp, client)

    waiting = asyncio.create_task(
        client.probe(Loop.SOVEREIGNLOOP, ("--version",), cwd="/work", timeout=LONG)
    )
    while not seen:
        await asyncio.sleep(0)
    request = CODEC.from_bytes(seen[0].body)
    assert isinstance(request, RunRequest)
    assert request.purpose is RunPurpose.PROBE
    assert (request.engine_id, request.args, request.cwd) == (
        "gptossloop",
        ("--version",),
        "/work",
    )
    assert request.start_by == NOW + LONG / 2
    reply_to = seen[0].properties.reply_to
    assert reply_to is not None
    answer = replace(client._lost(request, LONG), detail="answered")
    for message in (accepted(request), answer):
        await amqp.publish(
            "",
            reply_to,
            CODEC.to_bytes(message),
            AmqpProperties(correlation_id=str(request.run_id)),
        )

    assert await waiting == answer


async def test_a_probe_nothing_answers_is_none_and_names_the_pinned_engine() -> None:
    amqp, client = await _probe_client()
    seen = await _probed(amqp, client)

    answer = await client.probe(
        Loop.SOVEREIGNLOOP, ("--version",), cwd="/work", timeout=SHORT, engine_id="qwenloop"
    )

    assert answer is None
    request = CODEC.from_bytes(seen[0].body)
    assert isinstance(request, RunRequest)
    assert request.engine_id == "qwenloop"
    assert request.deadline_seconds == 1


async def test_a_probe_is_released_when_the_client_stops() -> None:
    amqp, client = await _probe_client()
    seen = await _probed(amqp, client)
    waiting = asyncio.create_task(
        client.probe(Loop.SOVEREIGNLOOP, ("--version",), cwd="/work", timeout=LONG)
    )
    while not seen:
        await asyncio.sleep(0)

    await client.stop()

    assert await waiting is None
