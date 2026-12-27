# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The queue, gate and ledger repositories report what they commit (`RepositoryTelemetry`),
and only what they commit: a refused or replayed write reports nothing it did not do.

Without a reporter (every other test, every tool that opens the database) a repository
behaves exactly as before, which the existing suites already prove."""

from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from uuid import UUID

import asyncpg
import pytest

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.vibey_error import VibeyError
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.postgres_human_gate_repository import (
    PostgresHumanGateRepository,
)
from vibey.infrastructure.engine.repositories.postgres_job_repository import PostgresJobRepository
from vibey.infrastructure.engine.repositories.postgres_ledger_repository import (
    PostgresLedgerRepository,
)

EXPIRED = timedelta(seconds=-1)


class Reporter:
    def __init__(self) -> None:
        self.events: list[tuple[object, ...]] = []

    def record_job_transition(self, project_id: UUID, transition: str) -> None:
        self.events.append(("job", transition))

    def record_leases_reaped(self, count: int) -> None:
        self.events.append(("reaped", count))

    def record_queue_depth(self, project_id: UUID, depth_by_state: Mapping[str, int]) -> None:
        self.events.append(("depth", dict(depth_by_state)))

    def record_gate(self, project_id: UUID, kind: str, outcome: str) -> None:
        self.events.append(("gate", kind, outcome))

    def record_ledger_append(self, project_id: UUID, kind: str, duration_seconds: float) -> None:
        assert duration_seconds >= 0
        self.events.append(("ledger", kind))


def _request(project_id: UUID, key: str, **extra: object) -> EnqueueRequest:
    return EnqueueRequest(
        project_id=project_id,
        cycle=1,
        phase=Phase.BUILD,
        kind="build.implement",
        idempotency_key=key,
        **extra,  # type: ignore[arg-type]
    )


async def test_a_job_reports_each_state_it_moves_through(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    reporter = Reporter()
    jobs = PostgresJobRepository(migrated_pool, telemetry=reporter)

    job = await jobs.enqueue(_request(project_id, "a"))
    claimed = await jobs.claim(project_id, owner="w", lease=timedelta(minutes=1))
    assert claimed is not None and claimed.id == job.id
    assert await jobs.ack(job.id, owner="w")

    assert reporter.events == [("job", "enqueued"), ("job", "claimed"), ("job", "acked")]


async def test_an_empty_claim_and_a_lost_lease_report_nothing(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    reporter = Reporter()
    jobs = PostgresJobRepository(migrated_pool, telemetry=reporter)
    assert await jobs.claim(project_id, owner="w", lease=timedelta(minutes=1)) is None
    # Someone else's lease: the write matched no row, so nothing happened to report.
    assert not await jobs.ack(project_id, owner="nobody")
    assert not await jobs.nack(project_id, owner="nobody", error={})
    assert not await jobs.park(project_id, owner="nobody")
    assert not await jobs.defer(project_id, owner="nobody", retry_at=datetime.now(UTC), error={})
    assert reporter.events == []


async def test_nack_park_and_defer_each_report_their_own_transition(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    reporter = Reporter()
    jobs = PostgresJobRepository(migrated_pool, telemetry=reporter)
    for key in ("n", "p", "d"):
        await jobs.enqueue(_request(project_id, key, max_attempts=5))
    reporter.events.clear()

    for transition in ("nack", "park", "defer"):
        job = await jobs.claim(project_id, owner="w", lease=timedelta(minutes=1))
        assert job is not None
        if transition == "nack":
            assert await jobs.nack(job.id, owner="w", error={"e": "x"})
        elif transition == "park":
            assert await jobs.park(job.id, owner="w")
        else:
            assert await jobs.defer(
                job.id, owner="w", retry_at=datetime.now(UTC) + timedelta(hours=1), error={}
            )

    assert [e for e in reporter.events if e != ("job", "claimed")] == [
        ("job", "nacked"),
        ("job", "parked"),
        ("job", "deferred"),
    ]


async def test_a_batch_reports_one_enqueue_per_request(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    reporter = Reporter()
    jobs = PostgresJobRepository(migrated_pool, telemetry=reporter)
    await jobs.enqueue_batch([_request(project_id, "x"), _request(project_id, "y")])
    assert reporter.events == [("job", "enqueued"), ("job", "enqueued")]


async def test_a_failed_batch_reports_nothing(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    reporter = Reporter()
    jobs = PostgresJobRepository(migrated_pool, telemetry=reporter)
    bad = _request(project_id, "z", depends_on_keys=("no-such-key",))
    with pytest.raises(LookupError):
        await jobs.enqueue_batch([_request(project_id, "ok"), bad])
    assert reporter.events == []


async def test_reaping_reports_the_count_and_a_quiet_reap_reports_zero(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    reporter = Reporter()
    jobs = PostgresJobRepository(migrated_pool, telemetry=reporter)
    assert await jobs.reap() == 0
    await jobs.enqueue(_request(project_id, "r", max_attempts=3))
    await jobs.claim(project_id, owner="dies", lease=EXPIRED)
    reporter.events.clear()
    assert await jobs.reap() == 1
    assert reporter.events == [("reaped", 1)]


async def test_queue_depth_is_reported_by_state_name(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    reporter = Reporter()
    jobs = PostgresJobRepository(migrated_pool, telemetry=reporter)
    await jobs.enqueue(_request(project_id, "d"))
    reporter.events.clear()
    depth = await jobs.queue_depth(project_id)
    ((_, reported),) = reporter.events
    assert isinstance(reported, dict)
    assert reported["ready"] == 1
    assert reported == {getattr(k, "value", str(k)): v for k, v in depth.items()}


async def test_a_gate_reports_raised_answered_and_replayed_but_not_refused(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    reporter = Reporter()
    gates = PostgresHumanGateRepository(migrated_pool, telemetry=reporter)
    gate = await gates.raise_gate(project_id, None, HumanGateRequest(kind="scope", prompt="?"))
    await gates.answer_once(
        gate.gate_id, answer={"a": 1}, answered_by="op", account=None, request_id="r1"
    )
    await gates.answer_once(
        gate.gate_id, answer={"a": 1}, answered_by="op", account=None, request_id="r1"
    )
    with pytest.raises(VibeyError):
        await gates.answer_once(
            gate.gate_id, answer={"a": 2}, answered_by="op", account=None, request_id="r2"
        )

    assert reporter.events == [
        ("gate", "scope", "raised"),
        ("gate", "scope", "answered"),
        ("gate", "scope", "replayed"),
    ]


async def test_a_ledger_append_reports_its_kind_after_it_commits(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    reporter = Reporter()
    ledger = PostgresLedgerRepository(migrated_pool, telemetry=reporter)
    body: dict[str, object] = {"n": 1}
    await ledger.append(
        LedgerEventDraft(
            project_id=project_id,
            cycle=1,
            phase=Phase.BUILD,
            kind=EventKind.TURN_REQUESTED,
            engine_id=None,
            job_id=None,
            causation_id=None,
            correlation_id=UUID(int=7),
            provenance=Provenance.AGENT,
            produced_at=datetime(2026, 1, 1, tzinfo=UTC),
            payload=body,
            digest=Ledger.digest_event(body),
        )
    )
    assert reporter.events == [("ledger", EventKind.TURN_REQUESTED.value)]
