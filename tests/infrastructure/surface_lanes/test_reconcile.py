# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The dead queue becomes rows: once each, guarded operations parked, parks ledgered."""

from __future__ import annotations

import hashlib
from datetime import timedelta
from pathlib import Path

from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.observability import LogLine, RecordingLogger
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.surface_records import (
    InMemorySurfaceDeadLetterRepository,
    InMemorySurfaceOperationRepository,
)
from tests.fakes.system import FakeClock
from vibey.domain.engine.contracts.surface_request import SurfaceRequest
from vibey.domain.engine.models.dead_letter_reason import DeadLetterReason
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.reply_status import ReplyStatus
from vibey.domain.engine.models.surface_caller import SurfaceCaller
from vibey.domain.engine.models.surface_dead_letter import SurfaceDeadLetter
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.domain.engine.services.surface_protocol_codec import SurfaceProtocolCodec
from vibey.domain.engine.services.surface_queue_names import SurfaceQueueNames
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)
from vibey.infrastructure.engine.models.surface_operation_state import SurfaceOperationState
from vibey.infrastructure.engine.services.interfaces.surface_dead_letter_reconciler_interface import (
    SurfaceDeadLetterReconcilerInterface,
)
from vibey.infrastructure.engine.services.surface_dead_letter_reconciler import (
    SurfaceDeadLetterReconciler,
)
from vibey.infrastructure.engine.services.surface_guarded_executor import SurfaceGuardedExecutor
from vibey.infrastructure.engine.services.surface_lane_topology import SurfaceLaneTopology
from vibey.infrastructure.engine.services.surface_ledger_recorder import SurfaceLedgerRecorder
from vibey.infrastructure.engine.services.surface_operation_handler import (
    SurfaceOperationHandler,
)

NAMES = SurfaceQueueNames()
CODEC = SurfaceProtocolCodec()
EMAIL = SurfaceName.EMAIL
MAIL = {"to_addr": "ann@example.test", "subject": "payroll", "body": "the figures"}


class Desk:
    def __init__(self, **settings: int) -> None:
        self.clock = FakeClock()
        self.client = InMemoryAmqpClient()
        self.logger = RecordingLogger()
        self.rows = InMemorySurfaceDeadLetterRepository(self.clock)
        self.operations = InMemorySurfaceOperationRepository(self.clock)
        self.ledger = InMemoryLedgerRepository(None)
        self.projects = InMemoryProjectRepository()
        self.settings = SurfacesConfig(**settings)  # type: ignore[arg-type]
        self.reconciler = SurfaceDeadLetterReconciler(
            surface=EMAIL,
            client=self.client,
            names=NAMES,
            dead_letters=self.rows,
            operations=self.operations,
            recorder=SurfaceLedgerRecorder(
                ledger=self.ledger,
                projects=self.projects,
                clock=self.clock,
                logger=self.logger,
            ),
            settings=self.settings,
            clock=self.clock,
            logger=self.logger,
            instance="one",
        )

    async def open(self) -> Desk:
        await self.client.connect()
        await SurfaceLaneTopology(self.client, NAMES, self.settings).declare(EMAIL)
        return self

    def request(
        self,
        operation: str = "send_email",
        args: dict[str, object] | None = None,
        *,
        surface: SurfaceName = EMAIL,
        caller: SurfaceCaller | None = None,
    ) -> SurfaceRequest:
        now = self.clock.now()
        return SurfaceRequest(
            request_id="r1",
            op_id="op-1",
            surface=surface,
            operation=operation,
            args=MAIL if args is None else args,
            requested_at=now,
            start_by=now + timedelta(seconds=30),
            caller=caller or SurfaceCaller(process="test"),
        )

    def evidence(self, request: SurfaceRequest | None = None) -> SurfaceDeadLetter:
        request = request or self.request()
        return SurfaceDeadLetter(
            surface=request.surface,
            operation=request.operation,
            op_id=request.op_id,
            request_id=request.request_id,
            reason=DeadLetterReason.OUTCOME_UNKNOWN,
            detail="the send may have happened",
            attempts=2,
            delivery_count=1,
            instance="earlier",
            dead_lettered_at=self.clock.now(),
            request=CODEC.encode_request(request),
            retained=True,
        )

    async def bury(self, dead: SurfaceDeadLetter) -> None:
        await self.client.publish(
            NAMES.dead_exchange(),
            NAMES.write_key(EMAIL),
            CODEC.dead_to_bytes(dead),
            AmqpProperties(message_id=dead.message_id, type="surface.dead"),
        )

    async def reject(self, body: bytes, message_id: str | None = None) -> None:
        """A message the lane itself dead-lettered, so the broker moved it."""
        await self.client.publish(
            NAMES.request_exchange(),
            NAMES.write_key(EMAIL),
            body,
            AmqpProperties(message_id=message_id),
        )
        delivery = await self.client.get(NAMES.write_queue(EMAIL))
        assert delivery is not None
        await delivery.dead_letter()

    async def started(self, request: SurfaceRequest) -> None:
        await self.operations.start(
            surface="email",
            op_id=request.op_id,
            operation=request.operation,
            request_digest=self.guarded().digest(request),
            request_id=request.request_id,
            instance="gone",
        )

    def guarded(self) -> SurfaceGuardedExecutor:
        handler = SurfaceOperationHandler(
            adapter=object(), settings=self.settings, clock=self.clock
        )
        return SurfaceGuardedExecutor(operations=self.operations, handler=handler, instance="one")

    async def state(self) -> SurfaceOperationState:
        row = await self.operations.get("email", "op-1")
        assert row is not None
        return row.state

    async def left(self) -> int | None:
        return await self.client.queue_depth(NAMES.dead_queue(EMAIL))

    def lines(self, event: str) -> list[LogLine]:
        return [line for line in self.logger.lines if line.event == event]


async def test_evidence_becomes_one_row() -> None:
    desk = await Desk().open()
    await desk.bury(desk.evidence())

    assert await desk.reconciler.drain() == 1

    (row,) = await desk.rows.recent()
    assert (row.surface, row.operation, row.op_id, row.request_id) == (
        "email",
        "send_email",
        "op-1",
        "r1",
    )
    assert (row.reason, row.dedupe_key) == ("outcome_unknown", "r1:outcome_unknown")
    assert (row.attempts, row.delivery_count, row.instance, row.retained) == (
        2,
        1,
        "earlier",
        True,
    )
    assert await desk.left() == 0
    (line,) = desk.lines("surface.dead_letters_drained")
    assert line.fields == {
        "surface": "email",
        "drained": 1,
        "recorded": 1,
        "duplicates": 0,
        "malformed": 0,
        "elapsed_ms": 0,
    }


async def test_the_same_evidence_twice_is_one_row() -> None:
    desk = await Desk().open()
    await desk.bury(desk.evidence())
    await desk.bury(desk.evidence())

    assert await desk.reconciler.drain() == 2

    assert len(await desk.rows.recent()) == 1
    assert desk.lines("surface.dead_letters_drained")[0].fields["duplicates"] == 1


async def test_an_empty_queue_says_nothing() -> None:
    desk = await Desk().open()

    assert await desk.reconciler.drain() == 0
    assert not desk.logger.lines


async def test_a_guarded_unknown_outcome_is_parked() -> None:
    desk = await Desk().open()
    request = desk.request()
    await desk.started(request)
    await desk.bury(desk.evidence(request))

    await desk.reconciler.drain()

    assert await desk.state() is SurfaceOperationState.PARKED
    later = await desk.guarded().execute(request)
    assert later.status is ReplyStatus.PARKED


async def test_a_done_operation_is_left_alone() -> None:
    desk = await Desk().open()
    await desk.started(desk.request())
    await desk.operations.finish(surface="email", op_id="op-1", state=SurfaceOperationState.DONE)
    await desk.bury(desk.evidence())

    await desk.reconciler.drain()

    assert await desk.state() is SurfaceOperationState.DONE


async def test_an_operation_that_finishes_during_the_park_is_left_done() -> None:
    desk = await Desk().open()
    await desk.started(desk.request())

    class Racing(InMemorySurfaceOperationRepository):
        async def finish(self, **kwargs: object) -> bool:
            await desk.operations.finish(
                surface="email", op_id="op-1", state=SurfaceOperationState.DONE
            )
            return await desk.operations.finish(**kwargs)  # type: ignore[arg-type]

        async def get(self, surface: str, op_id: str):  # type: ignore[no-untyped-def]
            return await desk.operations.get(surface, op_id)

    desk.reconciler = SurfaceDeadLetterReconciler(
        surface=EMAIL,
        client=desk.client,
        names=NAMES,
        dead_letters=desk.rows,
        operations=Racing(),
        recorder=SurfaceLedgerRecorder(
            ledger=desk.ledger, projects=desk.projects, clock=desk.clock, logger=desk.logger
        ),
        settings=desk.settings,
        clock=desk.clock,
        logger=desk.logger,
        instance="one",
    )
    await desk.bury(desk.evidence())

    assert await desk.reconciler.drain() == 1
    assert await desk.state() is SurfaceOperationState.DONE


async def test_a_delivery_limit_request_is_recorded() -> None:
    desk = await Desk(delivery_limit=1).open()
    await desk.client.publish(
        NAMES.request_exchange(),
        NAMES.write_key(EMAIL),
        CODEC.request_to_bytes(desk.request()),
        AmqpProperties(),
    )

    async def hold(_: AmqpDeliveryInterface) -> None:
        return None

    for _ in range(2):
        tag = await desk.client.consume(NAMES.write_queue(EMAIL), prefetch=1, handler=hold)
        await desk.client.simulate_channel_close(tag)

    await desk.reconciler.drain()

    (row,) = await desk.rows.recent()
    assert (row.reason, row.dedupe_key, row.attempts) == ("delivery_limit", "r1:delivery_limit", 0)
    assert "delivery_limit" in row.detail


async def test_a_wrong_surface_request_is_recorded() -> None:
    desk = await Desk().open()
    request = desk.request(
        "create_ticket", {"title": "t", "description": "d"}, surface=SurfaceName.TRACKER
    )
    await desk.reject(CODEC.request_to_bytes(request))

    await desk.reconciler.drain()

    (row,) = await desk.rows.recent()
    assert (row.surface, row.reason) == ("tracker", "wrong_surface")


async def test_a_malformed_body_keeps_only_its_digest() -> None:
    desk = await Desk().open()
    body = b"not json secret"
    digest = hashlib.sha256(body).hexdigest()
    await desk.reject(body)
    await desk.reject(b"other", message_id="m-9")

    assert await desk.reconciler.drain() == 2

    rows = {row.request_id: row for row in await desk.rows.recent()}
    row = rows[f"sha256:{digest}"]
    assert (row.reason, row.operation, row.op_id, row.retained) == ("malformed", "?", "?", False)
    assert row.request == {"bytes": len(body), "sha256": digest}
    assert row.dedupe_key == f"sha256:{digest}:malformed"
    assert "m-9" in rows
    assert desk.lines("surface.dead_letters_drained")[0].fields["malformed"] == 2


async def test_unreadable_evidence_is_recorded_as_malformed_not_retried() -> None:
    desk = await Desk().open()
    await desk.client.publish(
        NAMES.dead_exchange(),
        NAMES.write_key(EMAIL),
        b"{}",
        AmqpProperties(type="surface.dead"),
    )

    assert await desk.reconciler.drain() == 1

    (row,) = await desk.rows.recent()
    assert row.reason == "malformed"


async def test_secrets_are_digested_and_sends_are_retained() -> None:
    desk = await Desk().open()
    secret = desk.request(
        "set_secret", {"key": "k", "value": "hunter2"}, surface=SurfaceName.SECRETS
    )
    await desk.reject(CODEC.request_to_bytes(secret))
    await desk.reject(CODEC.request_to_bytes(desk.request()))

    await desk.reconciler.drain()

    rows = {row.surface: row for row in await desk.rows.recent()}
    assert "hunter2" not in str(rows["secrets"].request)
    assert rows["secrets"].retained is False
    assert rows["email"].retained is True
    assert rows["email"].request["args"] == MAIL


async def test_a_repository_failure_abandons_and_stops() -> None:
    desk = await Desk().open()
    await desk.bury(desk.evidence())
    await desk.reject(b"second")
    desk.rows.fail_next(ConnectionError("password=secret"))

    assert await desk.reconciler.drain() == 0

    assert await desk.left() == 2
    (line,) = desk.lines("surface.dead_letter_drain_failed")
    assert (line.level, line.fields["error"]) == ("error", "ConnectionError")
    assert "secret" not in repr(line)
    assert await desk.reconciler.drain() == 2
    assert len(await desk.rows.recent()) == 2


async def test_a_park_that_failed_after_the_row_is_done_on_redelivery() -> None:
    desk = await Desk().open()
    await desk.started(desk.request())
    await desk.bury(desk.evidence())
    desk.operations.fail_next(ConnectionError("down"))

    assert await desk.reconciler.drain() == 0
    assert await desk.reconciler.drain() == 1

    assert await desk.state() is SurfaceOperationState.PARKED


async def test_the_drain_is_bounded() -> None:
    desk = await Desk(dead_drain_batch=2).open()
    for body in (b"a", b"b", b"c"):
        await desk.reject(body)

    assert await desk.reconciler.drain() == 2
    assert await desk.left() == 1


async def test_a_project_park_is_ledgered(tmp_path: Path) -> None:
    desk = await Desk().open()
    project = await desk.projects.create("p", tmp_path, max_cycles=3, config={})
    await desk.projects.transition(project.project_id, expected=Phase.INTAKE, to=Phase.BUILD)
    caller = SurfaceCaller("worker", project.project_id)
    await desk.bury(desk.evidence(desk.request(caller=caller)))

    await desk.reconciler.drain()

    assert [e.kind for e in desk.ledger.events] == [EventKind.SURFACE_OPERATION_PARKED]


async def test_evidence_without_a_readable_caller_is_still_recorded() -> None:
    desk = await Desk().open()
    dead = desk.evidence()
    await desk.bury(
        SurfaceDeadLetter(**{**{f: getattr(dead, f) for f in dead.__slots__}, "request": {}})
    )

    assert await desk.reconciler.drain() == 1
    assert not desk.ledger.events


def test_reconciler_satisfies_its_interface() -> None:
    assert isinstance(Desk().reconciler, SurfaceDeadLetterReconcilerInterface)
