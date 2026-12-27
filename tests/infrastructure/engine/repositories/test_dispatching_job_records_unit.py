# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The RabbitMQ backend's job rows, outbox and relay over scripted results (#443).

Each result is scripted in the order the class asks for it."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest

from tests.fakes.dispatch_records import FakeDispatchOutboxWriter
from tests.fakes.observability import RecordingLogger
from tests.fakes.orm import FakeOrm, FakeResult
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.queue_rabbit_mq_config import QueueRabbitMqConfig
from vibey.domain.engine.services.job_dispatch import JobDispatch
from vibey.infrastructure.engine.repositories.dispatching_job_records import (
    DispatchingJobRecords,
)
from vibey.infrastructure.engine.services.dispatch_relay import DispatchRelay

PROJECT = UUID("00000000-0000-4000-8000-000000000001")
JOB = UUID("00000000-0000-4000-8000-000000000002")
AT = datetime(2026, 1, 1, tzinfo=UTC)
LEASE = timedelta(seconds=30)
DISPATCH = JobDispatch(JOB, PROJECT, 2, "build.implement", AT)


def _row(**overrides: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "id": JOB,
        "project_id": PROJECT,
        "cycle": 1,
        "phase": "build",
        "kind": "build.implement",
        "work_item_id": None,
        "idempotency_key": "k",
        "state": "ready",
        "priority": 0,
        "run_after": AT,
        "attempts": 0,
        "max_attempts": 3,
        "lease_owner": None,
        "lease_expires_at": None,
        "assigned_engine": None,
        "payload": {},
        "requirement": {},
        "created_at": AT,
        "updated_at": AT,
        "dispatch_seq": 2,
        "dispatched_at": None,
        "deps_met": True,
        "last_error": None,
        "bump_seq": None,
        "bump_named": False,
    }
    return {**row, **overrides}


def _appended() -> tuple[FakeResult, FakeResult]:
    """What one ledger append asks for: the new `seq`, then the event row read back."""
    event: dict[str, object] = dict.fromkeys(("engine_id", "job_id", "causation_id"))
    event.update(
        event_id=UUID(int=8),
        project_id=PROJECT,
        cycle=1,
        phase="build",
        seq=1,
        kind="JobEnqueued",
        correlation_id=PROJECT,
        provenance="trusted",
        produced_at=AT,
        payload={},
        digest="d",
    )
    return FakeResult(scalar=1), FakeResult([event])


def _ledgered(orm: FakeOrm) -> list[str]:
    """The kind of every event appended on the fake connection, in order."""
    return [
        statement.compile().params["param_4"]  # type: ignore[attr-defined]
        for statement in orm.connection.statements
        if str(statement).startswith("SELECT append_event(")
    ]


def _records(
    *results: FakeResult | BaseException,
) -> tuple[DispatchingJobRecords, FakeDispatchOutboxWriter, FakeOrm]:
    orm, writer = FakeOrm(*results), FakeDispatchOutboxWriter()
    return DispatchingJobRecords(orm, writer=writer), writer, orm  # type: ignore[arg-type]


async def test_acking_releases_each_unblocked_job_with_its_dispatch() -> None:
    records, writer, orm = _records(
        FakeResult([_row(state="succeeded")]), FakeResult([_row()]), *_appended()
    )

    ok, released = await records.ack_and_release(JOB, owner="w")

    assert ok and [d.job_id for d in released] == [JOB] == [d.job_id for d in writer.written]
    assert _ledgered(orm) == ["JobSucceeded"]


async def test_a_refused_ack_releases_nothing() -> None:
    records, writer, orm = _records()

    assert await records.ack(JOB, owner="w") is False
    assert writer.written == [] == _ledgered(orm)


@pytest.mark.parametrize(("state", "sent"), [("ready", 1), ("failed", 0)])
async def test_a_settle_writes_the_next_dispatch_only_for_a_ready_row(
    state: str, sent: int
) -> None:
    records, writer, orm = _records(FakeResult([_row(state=state)]), *_appended())

    assert await records.nack(JOB, owner="w", error={})
    assert len(writer.written) == sent
    assert _ledgered(orm) == ["JobAttemptFailed"]


async def test_a_refused_defer_changes_nothing() -> None:
    records, writer, orm = _records()

    assert await records.defer(JOB, owner="w", retry_at=AT, error={}) is False
    assert writer.written == [] == _ledgered(orm)


async def test_a_delivery_leases_the_row_it_points_at_or_nothing() -> None:
    records, _, orm = _records(FakeResult([_row(state="leased", lease_owner="w")]), *_appended())

    claimed = await records.claim_dispatched(DISPATCH, owner="w", lease=LEASE)

    assert claimed is not None and claimed.id == JOB
    assert await records.claim_dispatched(DISPATCH, owner="w", lease=LEASE) is None
    assert _ledgered(orm) == ["JobClaimed"]


async def test_a_snapshot_reads_the_row_or_nothing() -> None:
    records, _, _ = _records(FakeResult([_row()]))

    snapshot = await records.snapshot(JOB)

    assert snapshot is not None and (snapshot.dispatch_seq, snapshot.deps_met) == (2, True)
    assert await records.snapshot(JOB) is None


async def test_stamping_a_dispatch_reports_whether_a_row_matched() -> None:
    records, _, _ = _records(FakeResult(rowcount=1))

    assert await records.mark_dispatched(JOB, 2)
    assert await records.mark_dispatched(JOB, 2) is False


async def test_sweeping_sends_first_and_lost_dispatches_again() -> None:
    other = UUID(int=9)
    records, writer, _ = _records(
        FakeResult([_row(dispatch_seq=0), _row(id=other)]), FakeResult(scalar=1700)
    )

    assert await records.sweep_lost(redispatch_after=LEASE, limit=10) == 2
    assert [d.dispatch_seq for d in writer.written] == [1, 2]
    assert writer.keys[1].endswith(":sweep:1700")
    assert await records.sweep_lost(redispatch_after=LEASE, limit=10) == 0


async def test_a_dead_pointer_parks_its_row_behind_a_gate() -> None:
    records, _, orm = _records(
        FakeResult([_row(state="awaiting_human")]),
        *_appended(),
        FakeResult(scalar=UUID(int=3)),
    )

    assert await records.park_dead_letter(DISPATCH, delivery_limit=3)
    assert await records.park_dead_letter(DISPATCH, delivery_limit=3) is False
    assert _ledgered(orm) == ["JobParked"]


def _enqueue() -> EnqueueRequest:
    return EnqueueRequest(
        project_id=PROJECT,
        cycle=1,
        phase=Phase.BUILD,
        kind="build.implement",
        idempotency_key="k",
        payload={},
    )


class _Publisher:
    def __init__(self, failure: Exception | None = None) -> None:
        self.published: list[JobDispatch] = []
        self._failure = failure

    async def publish(self, dispatch: JobDispatch) -> None:
        if self._failure is not None:
            raise self._failure
        self.published.append(dispatch)


class _Stamps:
    def __init__(self) -> None:
        self.stamped: list[tuple[UUID, int]] = []

    async def mark_dispatched(self, job_id: UUID, dispatch_seq: int) -> bool:
        self.stamped.append((job_id, dispatch_seq))
        return True


def _outbox_row() -> dict[str, Any]:
    return {
        "id": UUID(int=4),
        "idempotency_key": "dispatch:k",
        "payload": JobDispatch.job_dispatch_codec().encode(DISPATCH),
        "status": "sending",
        "attempt_count": 0,
        "last_error": None,
        "created_at": AT,
        "sent_at": None,
    }


async def test_the_relay_publishes_the_outbox_and_stamps_each_row() -> None:
    orm = FakeOrm(FakeResult(rowcount=1), FakeResult([_outbox_row()]))
    publisher, stamps, logger = _Publisher(), _Stamps(), RecordingLogger()
    relay = DispatchRelay(
        orm,  # type: ignore[arg-type]
        publisher,
        stamps,  # type: ignore[arg-type]
        QueueRabbitMqConfig(),
        logger,
    )

    assert await relay.drain() == 1

    assert publisher.published == [DISPATCH] and stamps.stamped == [(JOB, 2)]
    await relay.publish(DISPATCH)
    assert len(publisher.published) == 2


async def test_a_flush_that_fails_is_only_said() -> None:
    logger = RecordingLogger()
    relay = DispatchRelay(
        FakeOrm(ConnectionError("away")),  # type: ignore[arg-type]
        _Publisher(),
        _Stamps(),  # type: ignore[arg-type]
        QueueRabbitMqConfig(),
        logger,
    )

    await relay.flush_soon()

    assert logger.events("warning") == ["queue.relay_failed"]


async def test_enqueueing_writes_the_first_dispatch_with_the_row() -> None:
    records, writer, orm = _records(
        FakeResult([_row(dispatch_seq=0)]),
        *_appended(),
        FakeResult(),
        FakeResult([_row(dispatch_seq=1)]),
    )

    job = await records.enqueue(_enqueue())

    assert [(d.job_id, d.dispatch_seq) for d in writer.written] == [(job.id, 1)]
    assert _ledgered(orm) == ["JobEnqueued"]


async def test_a_job_that_still_waits_is_enqueued_without_a_dispatch() -> None:
    records, writer, orm = _records(FakeResult([_row(dispatch_seq=0)]), *_appended())

    await records.enqueue(_enqueue())

    assert writer.written == []
    assert _ledgered(orm) == ["JobEnqueued"]
