# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A parked operation is granted once by a person: republished, answered, ledgered (7.c)."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.observability import RecordingLogger
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.surface_records import (
    InMemorySurfaceDeadLetterRepository,
    InMemorySurfaceOperationRepository,
)
from tests.fakes.system import FakeClock
from vibey.domain.engine.contracts.surface_request import SurfaceRequest
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.reply_status import ReplyStatus
from vibey.domain.engine.models.requeue_refused import RequeueRefused
from vibey.domain.engine.models.surface_caller import SurfaceCaller
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.domain.engine.services.surface_protocol_codec import SurfaceProtocolCodec
from vibey.domain.engine.services.surface_queue_names import SurfaceQueueNames
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.models.surface_dead_letter_entry import SurfaceDeadLetterEntry
from vibey.infrastructure.engine.models.surface_operation_state import SurfaceOperationState
from vibey.infrastructure.engine.services.in_memory_email import InMemoryEmail
from vibey.infrastructure.engine.services.interfaces.surface_requeuer_interface import (
    SurfaceRequeuerInterface,
)
from vibey.infrastructure.engine.services.surface_guarded_executor import SurfaceGuardedExecutor
from vibey.infrastructure.engine.services.surface_lane_topology import SurfaceLaneTopology
from vibey.infrastructure.engine.services.surface_ledger_recorder import SurfaceLedgerRecorder
from vibey.infrastructure.engine.services.surface_operation_handler import (
    SurfaceOperationHandler,
)
from vibey.infrastructure.engine.services.surface_requeuer import SurfaceRequeuer

NAMES = SurfaceQueueNames()
CODEC = SurfaceProtocolCodec()
MAIL = {"to_addr": "ann@example.test", "subject": "payroll", "body": "the figures"}


class Desk:
    def __init__(self) -> None:
        self.clock = FakeClock()
        self.client = InMemoryAmqpClient()
        self.settings = SurfacesConfig(send_start_by_seconds=600, write_timeout_seconds=45)
        self.rows = InMemorySurfaceDeadLetterRepository(self.clock)
        self.operations = InMemorySurfaceOperationRepository(self.clock)
        self.ledger = InMemoryLedgerRepository(None)
        self.projects = InMemoryProjectRepository()
        self.topology = SurfaceLaneTopology(self.client, NAMES, self.settings)
        self.email = InMemoryEmail()
        self.guard = SurfaceGuardedExecutor(
            operations=self.operations,
            handler=SurfaceOperationHandler(
                adapter=self.email, settings=self.settings, clock=self.clock
            ),
            instance="lane-a",
        )
        self.requeuer = SurfaceRequeuer(
            dead_letters=self.rows,
            client=self.client,
            topology=self.topology,
            names=NAMES,
            settings=self.settings,
            recorder=SurfaceLedgerRecorder(
                ledger=self.ledger,
                projects=self.projects,
                clock=self.clock,
                logger=RecordingLogger(),
            ),
            clock=self.clock,
        )

    async def open(self) -> Desk:
        await self.client.connect()
        return self

    def request(
        self,
        *,
        surface: SurfaceName = SurfaceName.EMAIL,
        operation: str = "send_email",
        args: dict[str, object] | None = None,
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

    async def park(
        self,
        request: SurfaceRequest | None = None,
        *,
        retained: bool = True,
        reason: str = "outcome_unknown",
        stored: dict[str, object] | None = None,
    ) -> UUID:
        request = request or self.request()
        await self.rows.record(
            SurfaceDeadLetterEntry(
                surface=request.surface.value,
                operation=request.operation,
                op_id=request.op_id,
                request_id=request.request_id,
                dedupe_key=str(uuid4()),
                reason=reason,
                detail="the lane died",
                attempts=1,
                delivery_count=1,
                instance="lane-z",
                dead_lettered_at=self.clock.now(),
                request=CODEC.encode_request(request) if stored is None else stored,
                retained=retained,
            )
        )
        (row,) = await self.rows.recent(include_answered=True)
        return row.id

    async def published(self, surface: SurfaceName = SurfaceName.EMAIL) -> list[SurfaceRequest]:
        found = []
        while delivery := await self.client.get(NAMES.write_queue(surface)):
            assert delivery.properties.type == "surface.request"
            assert delivery.properties.reply_to is None
            found.append(CODEC.request_from_bytes(delivery.body))
            await delivery.complete()
        return found


async def test_a_retained_send_is_granted_once() -> None:
    desk = await Desk().open()
    original = desk.request()
    letter = await desk.park(original)
    before = await desk.rows.get(letter)

    result = await desk.requeuer.requeue(letter, answered_by="ada")

    (grant,) = await desk.published()
    assert (grant.grant, grant.op_id, grant.caller) == (True, "op-1", original.caller)
    assert grant.request_id == result.request_id != original.request_id
    assert grant.start_by - grant.requested_at == timedelta(seconds=600)
    assert (result.dead_letter_id, result.surface, result.operation, result.op_id) == (
        letter,
        "email",
        "send_email",
        "op-1",
    )
    after = await desk.rows.get(letter)
    assert (after.answered_by, after.requeue_request_id) == ("ada", result.request_id)
    assert (after.request, after.detail, after.reason) == (
        before.request,
        before.detail,
        before.reason,
    )


async def test_a_write_gets_the_write_window() -> None:
    desk = await Desk().open()
    write = desk.request(
        surface=SurfaceName.CACHE, operation="set", args={"key": "k", "value": "v", "ttl": 5}
    )

    await desk.requeuer.requeue(await desk.park(write), answered_by="ada")

    (grant,) = await desk.published(SurfaceName.CACHE)
    assert grant.start_by - grant.requested_at == timedelta(seconds=45)


async def test_the_grant_sends_once_through_the_guard() -> None:
    desk = await Desk().open()
    original = desk.request()
    await desk.operations.start(
        surface="email",
        op_id="op-1",
        operation="send_email",
        request_digest=desk.guard.digest(original),
        request_id="r0",
        instance="lane-z",
    )
    assert (await desk.guard.execute(original)).status is ReplyStatus.PARKED
    letter = await desk.park(original)

    await desk.requeuer.requeue(letter, answered_by="ada")
    (grant,) = await desk.published()
    first = await desk.guard.execute(grant)
    raced = await desk.guard.execute(grant)

    assert (first.status, raced.replayed) == (ReplyStatus.OK, True)
    assert len(desk.email.sent) == 1
    row = await desk.operations.get("email", "op-1")
    assert row.state is SurfaceOperationState.DONE


@pytest.mark.parametrize(
    ("given", "message"),
    [
        (
            {"retained": False},
            "did not keep its request (it carried a secret or bytes); only the caller that "
            "made email.send_email (op op-1) holds the value",
        ),
        ({"reason": "malformed"}, "the stored request is not a valid surface request"),
        ({"reason": "wrong_surface"}, "the stored request is not a valid surface request"),
        ({"stored": {"schema": "nonsense"}}, "the stored request is not a valid surface request"),
    ],
)
async def test_refusals_name_their_reason(given: dict[str, object], message: str) -> None:
    desk = await Desk().open()
    letter = await desk.park(**given)  # type: ignore[arg-type]

    with pytest.raises(RequeueRefused) as refused:
        await desk.requeuer.requeue(letter, answered_by="ada")

    assert message in str(refused.value)
    assert refused.value.reason == str(refused.value)
    assert (await desk.rows.get(letter)).answered_at is None


async def test_an_unknown_and_an_answered_row_are_refused() -> None:
    desk = await Desk().open()
    missing = uuid4()
    with pytest.raises(RequeueRefused, match=f"^no dead letter {missing}$"):
        await desk.requeuer.requeue(missing, answered_by="ada")
    letter = await desk.park()
    await desk.requeuer.requeue(letter, answered_by="ada")
    at = desk.clock.now().isoformat()

    with pytest.raises(RequeueRefused) as refused:
        await desk.requeuer.requeue(letter, answered_by="bob")

    assert str(refused.value) == f"dead letter {letter} was already answered at {at} by ada"
    assert len(await desk.published()) == 1


async def test_a_row_answered_in_between_says_the_grant_went_out() -> None:
    desk = await Desk().open()
    letter = await desk.park()

    class Raced(InMemorySurfaceDeadLetterRepository):
        async def mark_answered(self, *args: object, **kwargs: object) -> bool:
            return False

    raced = Raced(desk.clock)
    raced.__dict__.update(desk.rows.__dict__)
    requeuer = SurfaceRequeuer(
        dead_letters=raced,
        client=desk.client,
        topology=desk.topology,
        names=NAMES,
        settings=desk.settings,
        recorder=SurfaceLedgerRecorder(
            ledger=desk.ledger,
            projects=desk.projects,
            clock=desk.clock,
            logger=RecordingLogger(),
        ),
        clock=desk.clock,
    )

    with pytest.raises(RequeueRefused, match="another person answered it first"):
        await requeuer.requeue(letter, answered_by="ada")

    assert len(await desk.published()) == 1


async def test_a_refused_publish_marks_nothing() -> None:
    desk = await Desk().open()
    letter = await desk.park()
    await desk.topology.declare(SurfaceName.EMAIL)
    await desk.client.close()

    with pytest.raises(RequeueRefused, match="the bus refused the grant: .*nothing was marked"):
        await desk.requeuer.requeue(letter, answered_by="ada")

    assert (await desk.rows.get(letter)).answered_at is None
    assert not desk.ledger.events


async def test_the_grant_is_ledgered(tmp_path: Path) -> None:
    desk = await Desk().open()
    project = await desk.projects.create("p", tmp_path, max_cycles=3, config={})
    await desk.projects.transition(project.project_id, expected=Phase.INTAKE, to=Phase.BUILD)
    letter = await desk.park(desk.request(caller=SurfaceCaller("worker", project.project_id)))

    result = await desk.requeuer.requeue(letter, answered_by="ada")

    (event,) = desk.ledger.events
    assert event.kind is EventKind.SURFACE_OPERATION_REQUEUED
    assert event.payload["new_request_id"] == result.request_id
    assert event.payload["answered_by"] == "ada"


async def test_an_unnamed_person_cannot_answer() -> None:
    desk = await Desk().open()

    with pytest.raises(ValueError, match="answered_by"):
        await desk.requeuer.requeue(uuid4(), answered_by="  ")


async def test_requeuer_satisfies_its_interface() -> None:
    assert isinstance(Desk().requeuer, SurfaceRequeuerInterface)
