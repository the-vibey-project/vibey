# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import asyncpg
import pytest

from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.application.engine.services.worker_loop import WorkerLoop
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.gate_already_answered import GateAlreadyAnswered
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.repositories.postgres_human_gate_repository import (
    PostgresHumanGateRepository,
)
from vibey.infrastructure.engine.repositories.postgres_job_repository import PostgresJobRepository
from vibey.infrastructure.engine.repositories.postgres_ledger_repository import (
    PostgresLedgerRepository,
)

from .test_job_repository import LEASE, _request

RAISED = datetime(2026, 9, 24, 12, 0, tzinfo=UTC)


async def _other_project(owner: asyncpg.Pool) -> UUID:
    async with owner.acquire() as conn:
        pid = await conn.fetchval(
            "INSERT INTO project (name, repo_path, config) VALUES ($1, $2, '{}'::jsonb) "
            "RETURNING id",
            "other",
            "/tmp/other",
        )
    return UUID(str(pid))


async def _gate_row(
    owner: asyncpg.Pool,
    project_id: UUID,
    *,
    gate_id: UUID,
    raised_at: datetime,
    answered: bool = False,
) -> None:
    """A gate with the id and raise time the test names, written as the owner: setting
    `raised_at` is fixture work, not something the application does."""
    async with owner.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO human_gate (gate_id, project_id, kind, prompt, raised_at,
                                    answer, answered_at, answered_by)
            VALUES ($1, $2, 'approval', 'proceed?', $3, $4::jsonb, $5, $6)
            """,
            gate_id,
            project_id,
            raised_at,
            '{"verdict": "accept"}' if answered else None,
            raised_at if answered else None,
            "adam" if answered else None,
        )


class _ParkingHandler:
    async def handle(self, job: JobRecord) -> Queue.Outcome:
        return Park(HumanGateRequest(kind="approval", prompt="proceed with deploy?"))


async def test_raise_and_answer_round_trip(migrated_pool: asyncpg.Pool, project_id: UUID) -> None:
    jobs = PostgresJobRepository(migrated_pool)
    gates = PostgresHumanGateRepository(migrated_pool)
    job = await jobs.enqueue(_request(project_id))
    claimed = await jobs.claim(project_id, owner="w1", lease=LEASE)
    assert claimed is not None
    assert await jobs.park(job.id, owner="w1")

    raised = await gates.raise_gate(
        project_id,
        job.id,
        HumanGateRequest(kind="approval", prompt="proceed?", options=("yes", "no")),
    )

    assert raised.answered_at is None
    assert raised.prompt == "proceed?"
    assert raised.options == ("yes", "no")

    answered = await gates.answer(raised.gate_id, answer={"choice": "yes"}, answered_by="adam")

    assert answered.answered_at is not None
    assert answered.answered_by == "adam"
    assert answered.answer == {"choice": "yes"}

    fetched = await gates.get(raised.gate_id)
    assert fetched is not None
    assert fetched.answer == {"choice": "yes"}
    requeued = await jobs.get(job.id)
    assert requeued is not None
    assert requeued.state is JobState.READY


async def test_answer_nonexistent_gate_raises_lookup_error(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    from uuid import uuid4

    gates = PostgresHumanGateRepository(orm)
    with pytest.raises(LookupError, match="no gate"):
        await gates.answer(uuid4(), answer={"choice": "yes"}, answered_by="test")


async def test_answer_gate_with_no_job_id_skips_job_requeue(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    gates = PostgresHumanGateRepository(orm)

    raised = await gates.raise_gate(
        orm_project_id,
        None,
        HumanGateRequest(kind="approval", prompt="proceed?"),
    )

    answered = await gates.answer(raised.gate_id, answer={"choice": "yes"}, answered_by="test")
    assert answered.answered_at is not None
    assert answered.answer == {"choice": "yes"}


async def test_parked_job_releases_lease_immediately_and_worker_is_free(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    jobs = PostgresJobRepository(migrated_pool)
    gates = PostgresHumanGateRepository(migrated_pool)
    job = await jobs.enqueue(_request(project_id))
    other = await jobs.enqueue(_request(project_id, subject="other"))

    loop = WorkerLoop(jobs=jobs, gates=gates, handler=_ParkingHandler(), owner="w1", lease=LEASE)
    claimed = await loop.run_once(project_id)
    assert claimed is True

    record = await jobs.get(job.id)
    assert record is not None
    assert record.state is JobState.AWAITING_HUMAN
    assert record.lease_owner is None
    assert record.lease_expires_at is None

    # The worker is free within one loop iteration -- it can immediately
    # claim the next ready job rather than waiting out any lease.
    next_claim = await jobs.claim(project_id, owner="w1", lease=LEASE)
    assert next_claim is not None
    assert next_claim.id == other.id


async def test_the_repository_satisfies_its_port(orm: PostgresOrmInterface) -> None:
    assert isinstance(PostgresHumanGateRepository(orm), HumanGateRepositoryInterface)


async def test_open_all_is_empty_when_nothing_waits(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    assert await PostgresHumanGateRepository(orm).open_all() == ()


async def test_open_all_lists_every_projects_unanswered_gates_oldest_first(
    owner_pool: asyncpg.Pool, migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    other = await _other_project(owner_pool)
    newest, oldest, middle, answered = uuid4(), uuid4(), uuid4(), uuid4()
    await _gate_row(owner_pool, project_id, gate_id=newest, raised_at=RAISED + timedelta(minutes=2))
    await _gate_row(owner_pool, other, gate_id=oldest, raised_at=RAISED)
    await _gate_row(owner_pool, project_id, gate_id=middle, raised_at=RAISED + timedelta(minutes=1))
    # The oldest of all, but answered: it waits on no one.
    await _gate_row(
        owner_pool, other, gate_id=answered, raised_at=RAISED - timedelta(minutes=1), answered=True
    )

    listed = await PostgresHumanGateRepository(migrated_pool).open_all()

    assert [gate.gate_id for gate in listed] == [oldest, middle, newest]
    assert [gate.project_id for gate in listed] == [other, project_id, project_id]
    assert all(gate.answered_at is None and gate.answer is None for gate in listed)


async def test_open_all_breaks_a_raised_at_tie_by_gate_id(
    owner_pool: asyncpg.Pool, migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    low, high = UUID(int=1), UUID(int=2)
    await _gate_row(owner_pool, project_id, gate_id=high, raised_at=RAISED)
    await _gate_row(owner_pool, project_id, gate_id=low, raised_at=RAISED)

    listed = await PostgresHumanGateRepository(migrated_pool).open_all()

    assert [gate.gate_id for gate in listed] == [low, high]


async def test_open_all_reads_every_field_a_raised_gate_carries(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    jobs = PostgresJobRepository(orm)
    gates = PostgresHumanGateRepository(orm)
    job = await jobs.enqueue(_request(orm_project_id))
    raised = await gates.raise_gate(
        orm_project_id,
        job.id,
        HumanGateRequest(
            kind="choice",
            prompt="Deploy?",
            options=("local_only", "deploy"),
            default_answer="local_only",
            timeout_at=RAISED + timedelta(days=7),
        ),
    )

    assert await gates.open_all() == (raised,)
    assert await gates.open_all() == await gates.open_for_project(orm_project_id)


@pytest.mark.parametrize(
    ("answer", "state"),
    [({"choice": "abandon"}, JobState.CANCELLED), ({"choice": "requeue"}, JobState.READY)],
)
async def test_a_defect_gate_answered_abandon_cancels_its_job(
    migrated_pool: asyncpg.Pool, project_id: UUID, answer: dict[str, object], state: JobState
) -> None:
    """A person who chose to stop a defect is never second-guessed by the queue: the job
    is cancelled with the answer, in its transaction, and never claimed again. Any other
    answer runs it once more."""
    jobs = PostgresJobRepository(migrated_pool)
    gates = PostgresHumanGateRepository(migrated_pool)
    job = await jobs.enqueue(_request(project_id))
    assert await jobs.claim(project_id, owner="w1", lease=LEASE) is not None
    assert await jobs.park(job.id, owner="w1")
    raised = await gates.raise_gate(
        project_id,
        job.id,
        HumanGateRequest(kind="defect", prompt="failed alike", options=("requeue", "abandon")),
    )

    await gates.answer(raised.gate_id, answer=answer, answered_by="adam")

    record = await jobs.get(job.id)
    assert record is not None
    assert record.state is state
    if state is JobState.CANCELLED:
        assert await jobs.claim(project_id, owner="w2", lease=LEASE) is None


class _ReleaseRefusingAppender:
    """Appends everything but `JobReleased` (implements `EventAppenderInterface`)."""

    def __init__(self) -> None:
        self._real = LedgerRepository.default_event_appender()

    async def append(self, conn: Any, draft: LedgerEventDraft) -> LedgerEvent:
        if draft.kind is EventKind.JOB_RELEASED:
            raise RuntimeError("ledger down")
        return await self._real.append(conn, draft)


async def _parked_gate(pool: asyncpg.Pool, project_id: UUID) -> tuple[UUID, UUID]:
    jobs = PostgresJobRepository(pool)
    job = await jobs.enqueue(_request(project_id))
    assert await jobs.claim(project_id, owner="w1", lease=LEASE) is not None
    assert await jobs.park(job.id, owner="w1")
    gate = await PostgresHumanGateRepository(pool).raise_gate(
        project_id, job.id, HumanGateRequest(kind="approval", prompt="proceed?")
    )
    return job.id, gate.gate_id


async def _released(pool: asyncpg.Pool, project_id: UUID) -> list[LedgerEvent]:
    events = await PostgresLedgerRepository(pool).all_for_project(project_id)
    return [e for e in events if e.kind is EventKind.JOB_RELEASED]


async def test_answering_a_parked_jobs_gate_ledgers_job_released(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    job_id, gate_id = await _parked_gate(migrated_pool, project_id)
    gates = PostgresHumanGateRepository(migrated_pool)

    await gates.answer(gate_id, answer={"choice": "accept"}, answered_by="op")

    (event,) = await _released(migrated_pool, project_id)
    assert event.job_id == job_id
    assert event.payload["gate_id"] == str(gate_id)
    assert (event.payload["gate_kind"], event.payload["answered_by"]) == ("approval", "op")


async def test_a_second_answer_ledgers_nothing_more(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    _, gate_id = await _parked_gate(migrated_pool, project_id)
    gates = PostgresHumanGateRepository(migrated_pool)
    await gates.answer(gate_id, answer={"choice": "accept"}, answered_by="op")

    with pytest.raises(GateAlreadyAnswered):
        await gates.answer(gate_id, answer={"choice": "accept"}, answered_by="op")

    assert len(await _released(migrated_pool, project_id)) == 1


async def test_a_gate_without_a_parked_job_ledgers_nothing(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    gates = PostgresHumanGateRepository(migrated_pool)
    ask = HumanGateRequest(kind="approval", prompt="proceed?")
    ready = await PostgresJobRepository(migrated_pool).enqueue(_request(project_id))
    for job_id in (None, ready.id):
        gate = await gates.raise_gate(project_id, job_id, ask)
        await gates.answer(gate.gate_id, answer={"choice": "accept"}, answered_by="op")

    assert await _released(migrated_pool, project_id) == []


async def test_a_failed_append_leaves_the_gate_unanswered_and_the_job_parked(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    job_id, gate_id = await _parked_gate(migrated_pool, project_id)
    gates = PostgresHumanGateRepository(migrated_pool, appender=_ReleaseRefusingAppender())

    with pytest.raises(RuntimeError):
        await gates.answer(gate_id, answer={"choice": "accept"}, answered_by="op")

    gate = await gates.get(gate_id)
    job = await PostgresJobRepository(migrated_pool).get(job_id)
    assert gate is not None and gate.answered_at is None
    assert job is not None and job.state is JobState.AWAITING_HUMAN
