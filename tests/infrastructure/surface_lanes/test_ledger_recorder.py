# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every surface operation made for a project reaches its ledger, redacted (7.c, 8.g)."""

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.observability import RecordingLogger
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.system import FakeClock
from vibey.domain.engine.contracts.surface_request import SurfaceRequest
from vibey.domain.engine.models.dead_letter_reason import DeadLetterReason
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.reply_status import ReplyStatus
from vibey.domain.engine.models.surface_caller import SurfaceCaller
from vibey.domain.engine.models.surface_dead_letter import SurfaceDeadLetter
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.services.delivery_correlation import DeliveryCorrelation
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.publication_policy import PublicationPolicy
from vibey.infrastructure.engine.models.operation_outcome import OperationOutcome
from vibey.infrastructure.engine.services.interfaces.surface_ledger_recorder_interface import (
    SurfaceLedgerRecorderInterface,
)
from vibey.infrastructure.engine.services.surface_ledger_recorder import SurfaceLedgerRecorder

_AT = datetime(2026, 1, 1, tzinfo=UTC)
_ADDRESS = "ann@example.test"


class Desk:
    def __init__(self) -> None:
        self.ledger = InMemoryLedgerRepository(None)
        self.projects = InMemoryProjectRepository()
        self.log = RecordingLogger()
        self.clock = FakeClock(_AT)
        self.recorder = SurfaceLedgerRecorder(
            ledger=self.ledger, projects=self.projects, clock=self.clock, logger=self.log
        )

    async def caller(self, path: Path, job_id: UUID | None = None) -> SurfaceCaller:
        project = await self.projects.create("p", path, max_cycles=3, config={})
        await self.projects.transition(project.project_id, expected=Phase.INTAKE, to=Phase.BUILD)
        return SurfaceCaller("worker", project.project_id, job_id)

    def only(self) -> LedgerEvent:
        (event,) = [e for e in self.ledger.events if e.kind.value.startswith("SurfaceOperation")]
        return event

    def lines(self, level: str) -> list[str]:
        return [line.event for line in self.log.lines if line.level == level]


def _request(
    caller: SurfaceCaller,
    surface: SurfaceName = SurfaceName.EMAIL,
    operation: str = "send_email",
    args: dict[str, object] | None = None,
) -> SurfaceRequest:
    if args is None:
        args = {"to_addr": _ADDRESS, "subject": "payroll", "body": "the figures"}
    return SurfaceRequest(
        request_id="r1",
        op_id="op-1",
        surface=surface,
        operation=operation,
        args=args,
        requested_at=_AT,
        start_by=_AT + timedelta(hours=1),
        caller=caller,
    )


def _done(**changes: object) -> OperationOutcome:
    values: dict[str, object] = {
        "status": ReplyStatus.OK,
        "attempts": 1,
        "started_at": _AT + timedelta(milliseconds=250),
        "finished_at": _AT + timedelta(milliseconds=1250),
    }
    return OperationOutcome(**{**values, **changes})  # type: ignore[arg-type]


async def test_a_project_operation_is_ledgered_at_its_cycle_and_phase(tmp_path: Path) -> None:
    desk, job = Desk(), uuid4()
    caller = await desk.caller(tmp_path, job)

    assert await desk.recorder.record_outcome(_request(caller), _done(), instance="lane-a")

    event = desk.only()
    assert event.kind is EventKind.SURFACE_OPERATION_RECORDED
    assert (event.cycle, event.phase, event.job_id) == (1, Phase.BUILD, job)
    assert event.provenance is Provenance.TRUSTED
    assert event.correlation_id == DeliveryCorrelation().for_project(event.project_id).value
    assert {key: event.payload[key] for key in ("surface", "operation", "op_id", "status")} == {
        "surface": "email",
        "operation": "send_email",
        "op_id": "op-1",
        "status": "ok",
    }


async def test_secrets_never_reach_the_ledger_and_the_redaction_is_listed(
    tmp_path: Path,
) -> None:
    desk = Desk()
    request = _request(
        await desk.caller(tmp_path),
        SurfaceName.SECRETS,
        "set_secret",
        {"key": "db", "value": "hunter2"},
    )

    await desk.recorder.record_outcome(request, _done(), instance="lane-a")

    payload = desk.only().payload
    assert "hunter2" not in json.dumps(payload)
    assert {"path": "args.value", "class": "sensitive"} in payload["redactions"]


async def test_personal_details_are_digested(tmp_path: Path) -> None:
    desk = Desk()

    await desk.recorder.record_outcome(
        _request(await desk.caller(tmp_path)), _done(), instance="lane-a"
    )

    payload = desk.only().payload
    for name in ("to_addr", "subject", "body"):
        assert str(payload["args"][name]).startswith("sha256:")
        assert {"path": f"args.{name}", "class": "personal"} in payload["redactions"]


async def test_an_error_that_repeats_an_argument_is_withheld(tmp_path: Path) -> None:
    desk = Desk()
    outcome = _done(status=ReplyStatus.ERROR, detail=f"SMTPError: {_ADDRESS} refused")

    await desk.recorder.record_outcome(
        _request(await desk.caller(tmp_path)), outcome, instance="lane-a"
    )

    payload = desk.only().payload
    assert _ADDRESS not in json.dumps(payload)
    assert "withheld" in str(payload["detail"])
    assert {"path": "detail", "class": "personal"} in payload["redactions"]


async def test_a_request_that_cannot_be_redacted_is_recorded_without_its_arguments(
    tmp_path: Path,
) -> None:
    desk = Desk()
    request = _request(await desk.caller(tmp_path), args={"to_addr": _ADDRESS})
    outcome = _done(status=ReplyStatus.REJECTED, detail=f"missing subject for {_ADDRESS}")

    assert await desk.recorder.record_outcome(request, outcome, instance="lane-a")

    payload = desk.only().payload
    assert _ADDRESS not in json.dumps(payload)
    assert str(payload["args"]).startswith("sha256:")
    assert {"path": "args", "class": "sensitive"} in payload["redactions"]


async def test_measurements_ride_in_the_event(tmp_path: Path) -> None:
    desk = Desk()
    caller = await desk.caller(tmp_path)

    await desk.recorder.record_outcome(_request(caller), _done(), instance="lane-a")

    payload = desk.only().payload
    assert (payload["wait_ms"], payload["service_ms"], payload["instance"]) == (250, 1000, "lane-a")


async def test_an_outcome_that_never_started_has_no_measurement(tmp_path: Path) -> None:
    desk = Desk()
    outcome = _done(started_at=None, finished_at=None)

    await desk.recorder.record_outcome(
        _request(await desk.caller(tmp_path)), outcome, instance="lane-a"
    )

    assert (desk.only().payload["wait_ms"], desk.only().payload["service_ms"]) == (None, None)


async def test_no_project_is_logged_not_ledgered() -> None:
    desk = Desk()
    request = _request(SurfaceCaller("cli"))

    assert not await desk.recorder.record_outcome(request, _done(), instance="lane-a")

    assert desk.ledger.events == ()
    assert desk.lines("debug") == ["surface.operation.unledgered"]


async def test_an_unknown_project_is_a_warning() -> None:
    desk = Desk()
    request = _request(SurfaceCaller("worker", uuid4()))

    assert not await desk.recorder.record_outcome(request, _done(), instance="lane-a")

    assert desk.ledger.events == ()
    assert desk.lines("warning") == ["surface.operation.unledgered"]


async def test_a_failing_ledger_never_raises(tmp_path: Path) -> None:
    desk = Desk()
    caller = await desk.caller(tmp_path)
    desk.ledger.fail_next_append(ConnectionError("down"))

    assert not await desk.recorder.record_outcome(_request(caller), _done(), instance="lane-a")

    assert desk.lines("error") == ["surface.ledger_failed"]


def _dead(args: dict[str, object]) -> SurfaceDeadLetter:
    return SurfaceDeadLetter(
        surface=SurfaceName.EMAIL,
        operation="send_email",
        op_id="op-1",
        request_id="r1",
        reason=DeadLetterReason.OUTCOME_UNKNOWN,
        detail="began and never finished",
        attempts=1,
        delivery_count=2,
        instance="lane-a",
        dead_lettered_at=_AT,
        request={"args": args},
        retained=True,
    )


async def test_parks_and_requeues_are_ledgered(tmp_path: Path) -> None:
    desk, letter = Desk(), uuid4()
    caller = await desk.caller(tmp_path)
    args: dict[str, object] = {"to_addr": _ADDRESS, "subject": "s", "body": "b"}

    assert await desk.recorder.record_parked(_dead(args), caller)
    assert await desk.recorder.record_requeued(
        surface="email",
        operation="send_email",
        op_id="op-1",
        dead_letter_id=letter,
        new_request_id="r2",
        answered_by="Adam",
        caller=caller,
    )

    parked, requeued = desk.ledger.events[-2:]
    assert parked.kind is EventKind.SURFACE_OPERATION_PARKED
    assert set(parked.payload) == {
        "surface",
        "operation",
        "op_id",
        "request_id",
        "reason",
        "detail",
        "attempts",
        "delivery_count",
        "instance",
        "dead_lettered_at",
        "retained",
        "args",
        "redactions",
    }
    assert _ADDRESS not in json.dumps(parked.payload)
    assert requeued.kind is EventKind.SURFACE_OPERATION_REQUEUED
    assert requeued.payload == {
        "surface": "email",
        "operation": "send_email",
        "op_id": "op-1",
        "dead_letter_id": str(letter),
        "new_request_id": "r2",
        "answered_by": "Adam",
    }


async def test_a_dead_letter_with_no_arguments_is_still_recorded(tmp_path: Path) -> None:
    desk = Desk()
    bare = replace(_dead({}), request={})

    assert await desk.recorder.record_parked(bare, await desk.caller(tmp_path))

    assert str(desk.only().payload["args"]).startswith("sha256:")


@pytest.mark.parametrize(
    "kind",
    [
        EventKind.SURFACE_OPERATION_RECORDED,
        EventKind.SURFACE_OPERATION_PARKED,
        EventKind.SURFACE_OPERATION_REQUEUED,
    ],
)
def test_new_kinds_parse_and_are_not_published(kind: EventKind) -> None:
    assert Ledger.event_kind_parser().parse(kind.value) is kind
    assert kind in PublicationPolicy.WITHHELD_KINDS


def test_recorder_satisfies_its_interface() -> None:
    assert isinstance(Desk().recorder, SurfaceLedgerRecorderInterface)
