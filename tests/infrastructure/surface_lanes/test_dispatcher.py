# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One delivery: decode, dedupe, execute, reply or dead-letter, record, then settle."""

from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from pathlib import Path

import pytest

from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.observability import LogLine, RecordingLogger
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.surface_lanes import RecordingLatencyRecorder
from tests.fakes.surface_records import InMemorySurfaceOperationRepository
from tests.fakes.system import FakeClock
from vibey.domain.engine.contracts.surface_request import SurfaceRequest
from vibey.domain.engine.models.dead_letter_reason import DeadLetterReason
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.reply_status import ReplyStatus
from vibey.domain.engine.models.surface_caller import SurfaceCaller
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.domain.engine.services.surface_protocol_codec import SurfaceProtocolCodec
from vibey.domain.engine.services.surface_queue_names import SurfaceQueueNames
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)
from vibey.infrastructure.engine.models.operation_outcome import OperationOutcome
from vibey.infrastructure.engine.services.in_memory_tracker import InMemoryTracker
from vibey.infrastructure.engine.services.interfaces.surface_executor_interface import (
    SurfaceExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_request_dispatcher_interface import (
    SurfaceRequestDispatcherInterface,
)
from vibey.infrastructure.engine.services.surface_guarded_executor import SurfaceGuardedExecutor
from vibey.infrastructure.engine.services.surface_lane_meter import SurfaceLaneMeter
from vibey.infrastructure.engine.services.surface_lane_topology import SurfaceLaneTopology
from vibey.infrastructure.engine.services.surface_ledger_recorder import SurfaceLedgerRecorder
from vibey.infrastructure.engine.services.surface_operation_handler import (
    SurfaceOperationHandler,
)
from vibey.infrastructure.engine.services.surface_request_dispatcher import (
    SurfaceRequestDispatcher,
)

NAMES = SurfaceQueueNames()
CODEC = SurfaceProtocolCodec()
TICKET = {"title": "t", "description": "d"}
EMAIL = {"to_addr": "ann@example.test", "subject": "payroll", "body": "the figures"}


class Scripted(SurfaceExecutorInterface):
    """Answers with one outcome, or raises; `release` holds it until a test says."""

    def __init__(self, answer: OperationOutcome | Exception) -> None:
        self.answer = answer
        self.started = 0
        self.entered = asyncio.Event()
        self.release: asyncio.Event | None = None

    async def execute(self, request: SurfaceRequest) -> OperationOutcome:
        self.started += 1
        self.entered.set()
        if self.release is not None:
            await self.release.wait()
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


class RefusingDeadLetters(InMemoryAmqpClient):
    """A broker that refuses the evidence publish."""

    async def publish(
        self,
        exchange: str,
        routing_key: str,
        body: bytes,
        properties: AmqpProperties,
        *,
        mandatory: bool = True,
        confirm: bool = True,
    ) -> None:
        if exchange == NAMES.dead_exchange():
            raise ConnectionError("refused")
        await super().publish(
            exchange, routing_key, body, properties, mandatory=mandatory, confirm=confirm
        )


class Lane:
    def __init__(
        self,
        surface: SurfaceName = SurfaceName.TRACKER,
        executor: SurfaceExecutorInterface | None = None,
        guarded: SurfaceExecutorInterface | None = None,
        client: InMemoryAmqpClient | None = None,
    ) -> None:
        self.surface = surface
        self.clock = FakeClock()
        self.client = client or InMemoryAmqpClient()
        self.logger = RecordingLogger()
        self.latency = RecordingLatencyRecorder()
        self.ledger = InMemoryLedgerRepository(None)
        self.projects = InMemoryProjectRepository()
        self.meter = SurfaceLaneMeter(
            surface=surface,
            instance="one",
            logger=self.logger,
            clock=self.clock,
            latency=self.latency,
        )
        self.dispatcher = SurfaceRequestDispatcher(
            surface=surface,
            client=self.client,
            names=NAMES,
            executor=executor
            or SurfaceOperationHandler(
                adapter=InMemoryTracker(), settings=SurfacesConfig(), clock=self.clock
            ),
            guarded=guarded,
            recorder=SurfaceLedgerRecorder(
                ledger=self.ledger,
                projects=self.projects,
                clock=self.clock,
                logger=self.logger,
            ),
            meter=self.meter,
            clock=self.clock,
            logger=self.logger,
            instance="one",
            backend="memory",
            started_at=self.clock.now(),
        )

    async def open(self) -> Lane:
        await self.client.connect()
        topology = SurfaceLaneTopology(self.client, NAMES, SurfacesConfig())
        await topology.declare(self.surface)
        await self.client.declare_queue("replies")
        return self

    def request(
        self,
        operation: str = "create_ticket",
        args: dict[str, object] | None = None,
        *,
        surface: SurfaceName | None = None,
        caller: SurfaceCaller | None = None,
    ) -> SurfaceRequest:
        now = self.clock.now()
        return SurfaceRequest(
            request_id="r1",
            op_id="op-1",
            surface=surface or self.surface,
            operation=operation,
            args=TICKET if args is None else args,
            requested_at=now,
            start_by=now + timedelta(seconds=30),
            caller=caller or SurfaceCaller(process="test"),
        )

    async def deliver(
        self, request: SurfaceRequest | bytes, reply_to: str | None = "replies"
    ) -> AmqpDeliveryInterface:
        body = request if isinstance(request, bytes) else CODEC.request_to_bytes(request)
        await self.client.publish(
            NAMES.request_exchange(),
            NAMES.write_key(self.surface),
            body,
            AmqpProperties(reply_to=reply_to, correlation_id="r1"),
        )
        delivery = await self.client.get(NAMES.write_queue(self.surface))
        assert delivery is not None
        return delivery

    async def depth(self, queue: str) -> int | None:
        return await self.client.queue_depth(queue)

    async def replies(self) -> list[dict[str, object]]:
        found = []
        while (delivery := await self.client.get("replies")) is not None:
            found.append(json.loads(delivery.body))
            await delivery.complete()
        return found

    async def dead(self) -> list[AmqpDeliveryInterface]:
        found = []
        while (delivery := await self.client.get(NAMES.dead_queue(self.surface))) is not None:
            found.append(delivery)
        return found

    def lines(self, event: str) -> list[LogLine]:
        return [line for line in self.logger.lines if line.event == event]


def _failed(**changes: object) -> OperationOutcome:
    values: dict[str, object] = {
        "status": ReplyStatus.ERROR,
        "detail": "refused",
        "attempts": 2,
        "dead_reason": DeadLetterReason.FAILED,
    }
    return OperationOutcome(**{**values, **changes})  # type: ignore[arg-type]


async def test_a_malformed_message_is_dead_lettered_by_the_broker() -> None:
    lane = await Lane().open()
    delivery = await lane.deliver(b"not json secret")

    await lane.dispatcher.handle(delivery)

    (buried,) = await lane.dead()
    assert buried.body == b"not json secret"
    (line,) = lane.lines("surface.request_malformed")
    assert (line.level, line.fields) == ("warning", {"surface": "tracker", "bytes": 15})
    measured = await lane.meter.flush(lane.client, {})
    assert (measured["malformed"], measured["operations"]) == (1, 0)
    assert lane.dispatcher.active() == 0


async def test_a_request_for_another_surface_is_dead_lettered() -> None:
    lane = await Lane().open()
    request = lane.request("send_email", EMAIL, surface=SurfaceName.EMAIL)

    await lane.dispatcher.handle(await lane.deliver(request))

    assert len(await lane.dead()) == 1
    assert await lane.replies() == []
    (line,) = lane.lines("surface.request_wrong_surface")
    assert line.fields == {"surface": "tracker", "asked": "email"}
    assert (await lane.meter.flush(lane.client, {}))["malformed"] == 1


async def test_an_answer_is_replied_then_completed() -> None:
    lane = await Lane().open()
    delivery = await lane.deliver(lane.request())

    await lane.dispatcher.handle(delivery)

    exchange, key, _, properties = lane.client.published[-1]
    assert (exchange, key) == ("", "replies")
    assert (properties.correlation_id, properties.type, properties.delivery_mode) == (
        "r1",
        "surface.reply",
        1,
    )
    (reply,) = await lane.replies()
    assert (reply["status"], reply["instance"], reply["request_id"]) == ("ok", "one", "r1")
    assert reply["result"]
    assert not await delivery.complete()  # already settled
    assert lane.latency.recorded[0][0] == "surface.tracker.create_ticket"


async def test_a_failed_send_without_a_waiter_publishes_evidence_then_completes() -> None:
    lane = await Lane(SurfaceName.EMAIL, guarded=Scripted(_failed())).open()
    request = lane.request("send_email", EMAIL)
    delivery = await lane.deliver(request, reply_to=None)

    await lane.dispatcher.handle(delivery)

    (buried,) = await lane.dead()
    assert (buried.properties.message_id, buried.properties.type) == ("r1:failed", "surface.dead")
    dead = CODEC.dead_from_bytes(buried.body)
    assert (dead.reason, dead.attempts, dead.instance) == (DeadLetterReason.FAILED, 2, "one")
    args = dead.request["args"]
    assert isinstance(args, dict)
    assert args["subject"] == "payroll"  # a person's own words are kept, to requeue
    assert not await delivery.complete()
    assert await lane.depth(NAMES.write_queue(lane.surface)) == 0


async def test_a_successful_send_publishes_nothing_extra() -> None:
    lane = await Lane().open()

    await lane.dispatcher.handle(await lane.deliver(lane.request(), reply_to=None))

    assert await lane.dead() == []
    assert len(lane.client.published) == 1  # the request itself


async def test_a_parked_send_is_replied_and_dead_lettered() -> None:
    operations = InMemorySurfaceOperationRepository()
    guarded = SurfaceGuardedExecutor(
        operations=operations, handler=Scripted(_failed()), instance="one"
    )
    lane = await Lane(SurfaceName.EMAIL, guarded=guarded).open()
    request = lane.request("send_email", EMAIL)
    await operations.start(
        surface="email",
        op_id=request.op_id,
        operation=request.operation,
        request_digest=guarded.digest(request),
        request_id="earlier",
        instance="gone",
    )

    await lane.dispatcher.handle(await lane.deliver(request))

    assert [reply["status"] for reply in await lane.replies()] == ["parked"]
    (buried,) = await lane.dead()
    assert buried.properties.message_id == "r1:outcome_unknown"


async def test_a_waiter_is_told_instead_of_a_dead_letter() -> None:
    lane = await Lane(executor=Scripted(_failed())).open()

    await lane.dispatcher.handle(await lane.deliver(lane.request()))

    assert [reply["status"] for reply in await lane.replies()] == ["error"]
    assert await lane.dead() == []


async def test_a_refused_evidence_publish_abandons_the_delivery() -> None:
    lane = await Lane(executor=Scripted(_failed()), client=RefusingDeadLetters()).open()
    delivery = await lane.deliver(lane.request(), reply_to=None)

    await lane.dispatcher.handle(delivery)

    assert await lane.depth(NAMES.write_queue(lane.surface)) == 1
    assert not lane.ledger.events
    assert lane.lines("surface.dead_letter_failed")[0].level == "error"
    assert lane.dispatcher.active() == 0


async def test_a_persistent_refusal_stops_at_the_delivery_limit() -> None:
    lane = await Lane(executor=Scripted(_failed()), client=RefusingDeadLetters()).open()
    queue = NAMES.write_queue(lane.surface)
    delivery: AmqpDeliveryInterface | None = await lane.deliver(lane.request(), reply_to=None)
    handled = 0
    while delivery is not None and handled < 20:
        await lane.dispatcher.handle(delivery)
        handled += 1
        delivery = await lane.client.get(queue)

    assert handled == SurfacesConfig().delivery_limit + 1
    assert len(await lane.dead()) == 1  # the broker buried it: never retried forever


async def test_a_redelivery_while_active_starts_nothing() -> None:
    executor = Scripted(OperationOutcome(ReplyStatus.OK, result="T-1"))
    executor.release = asyncio.Event()
    lane = await Lane(executor=executor).open()
    first = await lane.deliver(lane.request())
    second = await lane.deliver(lane.request())
    running = asyncio.create_task(lane.dispatcher.handle(first))
    await executor.entered.wait()

    await lane.dispatcher.handle(second)

    assert (executor.started, lane.dispatcher.active()) == (1, 1)
    assert lane.lines("surface.redelivery_while_active")[0].level == "info"
    executor.release.set()
    await running
    assert len(await lane.replies()) == 1
    assert not await first.complete()
    assert not await second.complete()
    assert lane.dispatcher.active() == 0


async def test_ping_is_answered_by_the_lane() -> None:
    executor = Scripted(RuntimeError("must not run"))
    lane = await Lane(executor=executor).open()

    await lane.dispatcher.handle(await lane.deliver(lane.request("_ping", {})))

    (reply,) = await lane.replies()
    result = reply["result"]
    assert isinstance(result, dict)
    assert (result["surface"], result["instance"], result["backend"]) == (
        "tracker",
        "one",
        "memory",
    )
    assert result["started_at"] and isinstance(result["pid"], int)
    assert executor.started == 0


async def test_an_unexpected_executor_error_is_replied_as_error() -> None:
    lane = await Lane(executor=Scripted(RuntimeError("password=secret"))).open()

    await lane.dispatcher.handle(await lane.deliver(lane.request()))

    (reply,) = await lane.replies()
    assert (reply["status"], reply["detail"]) == ("error", "RuntimeError")
    (line,) = lane.lines("surface.executor_failed")
    assert line.level == "error" and "secret" not in repr(line)


async def test_a_reply_that_cannot_be_published_does_not_stop_the_rest() -> None:
    executor = Scripted(OperationOutcome(ReplyStatus.OK, result=object()))
    lane = await Lane(executor=executor).open()
    delivery = await lane.deliver(lane.request())

    await lane.dispatcher.handle(delivery)

    assert lane.lines("surface.reply_failed")[0].fields["error"] == "TypeError"
    assert not await delivery.complete()


async def test_arguments_that_cannot_be_redacted_are_digested_whole() -> None:
    lane = await Lane(SurfaceName.EMAIL, guarded=Scripted(_failed())).open()
    request = lane.request("send_email", {"to_addr": "ann@example.test"})

    await lane.dispatcher.handle(await lane.deliver(request, reply_to=None))

    (buried,) = await lane.dead()
    dead = CODEC.dead_from_bytes(buried.body)
    assert dead.retained is False
    assert "ann@" not in buried.body.decode()


async def test_the_ledger_is_written_before_the_ack(tmp_path: Path) -> None:
    lane = await Lane().open()
    project = await lane.projects.create("p", tmp_path, max_cycles=3, config={})
    await lane.projects.transition(project.project_id, expected=Phase.INTAKE, to=Phase.BUILD)
    caller = SurfaceCaller("worker", project.project_id)
    delivery = await lane.deliver(lane.request(caller=caller))
    seen: list[int] = []
    complete = delivery.complete

    class Watched:
        def __getattr__(self, name: str) -> object:
            return getattr(delivery, name)

        async def complete(self) -> bool:
            seen.append(len(lane.ledger.events))
            return await complete()

    await lane.dispatcher.handle(Watched())  # type: ignore[arg-type]

    assert seen == [1]
    assert lane.ledger.events[0].kind is EventKind.SURFACE_OPERATION_RECORDED


def test_guarded_surfaces_need_a_guarded_executor() -> None:
    with pytest.raises(ValueError, match="guarded"):
        Lane(SurfaceName.EMAIL)


def test_dispatcher_satisfies_its_interface() -> None:
    assert isinstance(Lane().dispatcher, SurfaceRequestDispatcherInterface)
