# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A send that cannot be deduplicated happens once, or a person is asked (ADR-0047 §8)."""

from datetime import UTC, datetime, timedelta

import pytest

from tests.fakes.surface_records import InMemorySurfaceOperationRepository
from tests.fakes.system import FakeClock
from vibey.domain.engine.contracts.surface_request import SurfaceRequest
from vibey.domain.engine.models.dead_letter_reason import DeadLetterReason
from vibey.domain.engine.models.reply_status import ReplyStatus
from vibey.domain.engine.models.surface_caller import SurfaceCaller
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.infrastructure.engine.models.operation_outcome import OperationOutcome
from vibey.infrastructure.engine.models.surface_operation_state import SurfaceOperationState
from vibey.infrastructure.engine.services.in_memory_email import InMemoryEmail
from vibey.infrastructure.engine.services.interfaces.surface_executor_interface import (
    SurfaceExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_guarded_executor_interface import (
    SurfaceGuardedExecutorInterface,
)
from vibey.infrastructure.engine.services.surface_guarded_executor import SurfaceGuardedExecutor
from vibey.infrastructure.engine.services.surface_operation_handler import SurfaceOperationHandler

_AT = datetime(2026, 1, 1, tzinfo=UTC)
_UNKNOWN = DeadLetterReason.OUTCOME_UNKNOWN


def _send(body: str = "hello", *, request_id: str = "r1", grant: bool = False) -> SurfaceRequest:
    return SurfaceRequest(
        request_id=request_id,
        op_id="op-1",
        surface=SurfaceName.EMAIL,
        operation="send_email",
        args={"to_addr": "a@example.test", "subject": "s", "body": body},
        requested_at=_AT,
        start_by=_AT + timedelta(hours=1),
        caller=SurfaceCaller("test", "host"),
        grant=grant,
    )


class Scripted:
    """An executor that does whatever a test needs done during the effect."""

    def __init__(self, *outcomes: ReplyStatus, during: object = None) -> None:
        self.outcomes = list(outcomes)
        self.ran = 0
        self._during = during

    async def execute(self, request: SurfaceRequest) -> OperationOutcome:
        self.ran += 1
        if self._during is not None:
            await self._during()  # type: ignore[operator]
        return OperationOutcome(self.outcomes.pop(0), detail="scripted")


class Desk:
    def __init__(self, handler: object = None, operations: object = None) -> None:
        self.email = InMemoryEmail()
        self.operations = operations or InMemorySurfaceOperationRepository()
        self.guard = SurfaceGuardedExecutor(
            operations=self.operations,  # type: ignore[arg-type]
            handler=handler  # type: ignore[arg-type]
            or SurfaceOperationHandler(
                adapter=self.email, settings=SurfacesConfig(), clock=FakeClock(_AT)
            ),
            instance="lane-a",
        )

    async def row(self) -> object:
        return await self.operations.get("email", "op-1")  # type: ignore[attr-defined]

    async def interrupted(self) -> None:
        """A delivery that wrote its intent and then died."""
        await self.operations.start(  # type: ignore[attr-defined]
            surface="email",
            op_id="op-1",
            operation="send_email",
            request_digest=self.guard.digest(_send()),
            request_id="r0",
            instance="lane-z",
        )


async def test_first_delivery_records_intent_then_result() -> None:
    desk = Desk()

    outcome = await desk.guard.execute(_send())

    assert (outcome.status, outcome.replayed) == (ReplyStatus.OK, False)
    assert len(desk.email.sent) == 1
    row = await desk.row()
    assert (row.state, row.instance, row.attempts) == (SurfaceOperationState.DONE, "lane-a", 1)


async def test_a_redelivery_is_answered_from_the_record() -> None:
    desk = Desk()
    await desk.guard.execute(_send())

    again = await desk.guard.execute(_send(request_id="r2"))

    assert (again.status, again.replayed) == (ReplyStatus.OK, True)
    assert "first delivery" in again.detail
    assert len(desk.email.sent) == 1


async def test_a_started_row_parks_and_sends_nothing() -> None:
    desk = Desk()
    await desk.interrupted()

    outcome = await desk.guard.execute(_send(grant=True))

    # Not even a grant runs it: the first attempt may still be under way.
    assert (outcome.status, outcome.dead_reason) == (ReplyStatus.PARKED, _UNKNOWN)
    assert desk.email.sent == []
    assert (await desk.row()).state is SurfaceOperationState.PARKED


async def test_parked_waits_for_a_grant_and_a_grant_runs_once() -> None:
    desk = Desk()
    await desk.interrupted()
    await desk.guard.execute(_send())

    waiting = await desk.guard.execute(_send(request_id="r2"))
    granted = await desk.guard.execute(_send(request_id="r3", grant=True))
    after = await desk.guard.execute(_send(request_id="r4", grant=True))

    assert (waiting.status, waiting.dead_reason) == (ReplyStatus.PARKED, None)
    assert "vibey surface requeue" in waiting.detail
    assert (granted.status, after.replayed) == (ReplyStatus.OK, True)
    assert len(desk.email.sent) == 1
    row = await desk.row()
    assert (row.state, row.attempts) == (SurfaceOperationState.DONE, 2)


async def test_a_reused_key_with_other_arguments_is_rejected() -> None:
    desk = Desk()
    await desk.guard.execute(_send())

    outcome = await desk.guard.execute(_send("another body"))

    assert outcome.status is ReplyStatus.REJECTED
    assert outcome.dead_reason is DeadLetterReason.KEY_REUSED
    assert len(desk.email.sent) == 1


@pytest.mark.parametrize(
    ("status", "state"),
    [
        (ReplyStatus.OK, SurfaceOperationState.DONE),
        (ReplyStatus.PARKED, SurfaceOperationState.PARKED),
        (ReplyStatus.ERROR, SurfaceOperationState.FAILED),
        (ReplyStatus.EXPIRED, SurfaceOperationState.FAILED),
        (ReplyStatus.REJECTED, SurfaceOperationState.FAILED),
    ],
)
async def test_handler_outcomes_are_recorded_by_state(
    status: ReplyStatus, state: SurfaceOperationState
) -> None:
    handler = Scripted(status, ReplyStatus.OK)
    desk = Desk(handler)

    assert (await desk.guard.execute(_send())).status is status
    assert (await desk.row()).state is state
    await desk.guard.execute(_send(request_id="r2"))

    # Only a failure, which had no effect, runs again.
    assert handler.ran == (2 if state is SurfaceOperationState.FAILED else 1)


async def test_an_effect_whose_result_was_never_recorded_parks_the_next_delivery() -> None:
    operations = InMemorySurfaceOperationRepository()

    async def lose_the_database() -> None:
        operations.fail_next(ConnectionError("down"))

    desk = Desk(Scripted(ReplyStatus.OK, during=lose_the_database), operations)
    with pytest.raises(ConnectionError):
        await desk.guard.execute(_send())

    outcome = await desk.guard.execute(_send(request_id="r2"))

    assert (outcome.status, outcome.dead_reason) == (ReplyStatus.PARKED, _UNKNOWN)


class Racing(InMemorySurfaceOperationRepository):
    """Another delivery acts just before this one's write."""

    def __init__(self, before: str) -> None:
        super().__init__()
        self._before = before

    async def start(self, **asked: str) -> bool:
        if self._before == "start":
            self._before = ""
            await super().start(**{**asked, "request_id": "theirs"})
            await super().finish(surface="email", op_id="op-1", state=SurfaceOperationState.DONE)
        return await super().start(**asked)

    async def finish(self, **asked: object) -> bool:
        if self._before == "park" and asked.get("expected") is not None:
            self._before = ""
            await super().finish(surface="email", op_id="op-1", state=SurfaceOperationState.DONE)
        return await super().finish(**asked)  # type: ignore[arg-type]

    async def restart(self, **asked: str) -> bool:
        if self._before == "restart":
            self._before = ""
            await super().restart(**{**asked, "request_id": "theirs"})
        return await super().restart(**asked)


async def test_a_lost_start_race_follows_the_winner_s_row() -> None:
    desk = Desk(operations=Racing("start"))

    outcome = await desk.guard.execute(_send())

    assert (outcome.status, outcome.replayed) == (ReplyStatus.OK, True)
    assert desk.email.sent == []


async def test_a_finish_that_lands_before_the_park_is_not_overwritten() -> None:
    desk = Desk(operations=Racing("park"))
    await desk.interrupted()

    outcome = await desk.guard.execute(_send())

    assert (outcome.status, outcome.replayed) == (ReplyStatus.OK, True)
    assert (await desk.row()).state is SurfaceOperationState.DONE


async def test_a_lost_restart_race_parks_rather_than_sending_twice() -> None:
    handler = Scripted(ReplyStatus.ERROR)
    desk = Desk(handler, Racing("restart"))
    await desk.guard.execute(_send())

    outcome = await desk.guard.execute(_send(request_id="r2"))

    assert (outcome.status, handler.ran) == (ReplyStatus.PARKED, 1)


async def test_a_non_guarded_operation_is_refused() -> None:
    request = SurfaceRequest(
        request_id="r1",
        op_id="op-1",
        surface=SurfaceName.DOCS,
        operation="update_page",
        args={"page_id": "1", "content": "c"},
        requested_at=_AT,
        start_by=_AT,
        caller=SurfaceCaller("test", "host"),
    )
    with pytest.raises(ValueError, match="guarded"):
        await Desk().guard.execute(request)


def test_executor_satisfies_its_interfaces() -> None:
    guard = Desk().guard
    assert isinstance(guard, SurfaceGuardedExecutorInterface)
    assert isinstance(guard, SurfaceExecutorInterface)
