# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import asyncpg
import pytest
from sqlalchemy.exc import StatementError

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.postgres_job_repository import PostgresJobRepository
from vibey.infrastructure.engine.repositories.postgres_ledger_repository import (
    PostgresLedgerRepository,
)

LEASE = timedelta(seconds=30)


def _request(project_id: UUID, subject: str = "item-001", **overrides: object) -> EnqueueRequest:
    defaults: dict[str, object] = {
        "project_id": project_id,
        "cycle": 1,
        "phase": Phase.BUILD,
        "kind": "build.implement",
        "idempotency_key": f"key-{subject}",
        "payload": {"subject": subject},
    }
    defaults.update(overrides)
    return EnqueueRequest(**defaults)  # type: ignore[arg-type]


async def test_enqueue_creates_a_ready_job(migrated_pool: asyncpg.Pool, project_id: UUID) -> None:
    repo = PostgresJobRepository(migrated_pool)

    job = await repo.enqueue(_request(project_id))

    assert job.state is JobState.READY
    assert job.project_id == project_id
    assert job.kind == "build.implement"
    assert job.payload["subject"] == "item-001"


async def test_enqueue_is_idempotent(migrated_pool: asyncpg.Pool, project_id: UUID) -> None:
    repo = PostgresJobRepository(migrated_pool)
    request = _request(project_id)

    first = await repo.enqueue(request)
    second = await repo.enqueue(request)

    assert first.id == second.id

    async with migrated_pool.acquire() as conn:
        count = await conn.fetchval(
            "SELECT count(*) FROM job WHERE project_id = $1 AND idempotency_key = $2",
            project_id,
            request.idempotency_key,
        )
    assert count == 1


async def test_claim_leases_the_highest_priority_ready_job(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    await repo.enqueue(_request(project_id, subject="low"))
    high = await repo.enqueue(_request(project_id, subject="high"))
    # No request can set a priority (ADR-0054): only the database can, so a test does.
    async with migrated_pool.acquire() as conn:
        await conn.execute("UPDATE job SET priority = 10 WHERE id = $1", high.id)

    claimed = await repo.claim(project_id, owner="worker-1", lease=LEASE)

    assert claimed is not None
    assert claimed.id == high.id
    assert claimed.state is JobState.LEASED
    assert claimed.lease_owner == "worker-1"
    assert claimed.attempts == 1


def test_an_enqueue_request_cannot_carry_a_priority() -> None:
    """ADR-0054: the only way to reorder the queue is a bump, through the grant. A
    `priority` on the request would be a second, grant-free way, so there is none."""
    import dataclasses

    assert "priority" not in {field.name for field in dataclasses.fields(EnqueueRequest)}


async def test_every_enqueued_job_starts_at_priority_zero(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    job = await PostgresJobRepository(migrated_pool).enqueue(_request(project_id))
    assert job.priority == 0


async def test_claim_returns_none_when_nothing_ready(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    assert await repo.claim(project_id, owner="worker-1", lease=LEASE) is None


async def test_two_workers_never_claim_the_same_job(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    job = await repo.enqueue(_request(project_id))

    results = await asyncio.gather(
        repo.claim(project_id, owner="worker-1", lease=LEASE),
        repo.claim(project_id, owner="worker-2", lease=LEASE),
    )

    non_none = [r for r in results if r is not None]
    assert len(non_none) == 1
    assert non_none[0].id == job.id


async def test_heartbeat_extends_the_lease(migrated_pool: asyncpg.Pool, project_id: UUID) -> None:
    repo = PostgresJobRepository(migrated_pool)
    job = await repo.enqueue(_request(project_id))
    claimed = await repo.claim(project_id, owner="worker-1", lease=LEASE)
    assert claimed is not None

    ok = await repo.heartbeat(job.id, owner="worker-1", lease=LEASE)

    assert ok is True


async def test_heartbeat_fails_for_wrong_owner(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    job = await repo.enqueue(_request(project_id))
    await repo.claim(project_id, owner="worker-1", lease=LEASE)

    ok = await repo.heartbeat(job.id, owner="worker-2", lease=LEASE)

    assert ok is False


async def test_ack_marks_succeeded_and_releases_lease(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    job = await repo.enqueue(_request(project_id))
    await repo.claim(project_id, owner="worker-1", lease=LEASE)

    ok = await repo.ack(job.id, owner="worker-1")

    assert ok is True
    record = await repo.get(job.id)
    assert record is not None
    assert record.state is JobState.SUCCEEDED
    assert record.lease_owner is None


async def test_nack_reschedules_as_ready_when_attempts_remain(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    job = await repo.enqueue(_request(project_id, max_attempts=7))
    await repo.claim(project_id, owner="worker-1", lease=LEASE)

    ok = await repo.nack(job.id, owner="worker-1", error={"message": "boom"})

    assert ok is True
    record = await repo.get(job.id)
    assert record is not None
    assert record.state is JobState.READY
    assert record.last_error == {"message": "boom"}


async def test_nack_marks_failed_once_max_attempts_reached(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    job = await repo.enqueue(_request(project_id, max_attempts=1))
    await repo.claim(project_id, owner="worker-1", lease=LEASE)

    await repo.nack(job.id, owner="worker-1", error={"message": "boom"})

    record = await repo.get(job.id)
    assert record is not None
    assert record.state is JobState.FAILED


async def test_grant_attempts_widens_the_bound_so_the_next_nack_retries(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    """ADR-0024: the grant has to reach the row, because nack decides
    'failed' from the row's own max_attempts."""
    repo = PostgresJobRepository(migrated_pool)
    job = await repo.enqueue(_request(project_id, max_attempts=1))
    await repo.claim(project_id, owner="worker-1", lease=LEASE)

    assert await repo.grant_attempts(job.id, owner="worker-1", max_attempts=4) is True
    await repo.nack(job.id, owner="worker-1", error={"message": "boom"})

    record = await repo.get(job.id)
    assert record is not None
    assert record.max_attempts == 4
    assert record.state is JobState.READY


async def test_grant_attempts_never_narrows_the_bound(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    job = await repo.enqueue(_request(project_id, max_attempts=7))
    await repo.claim(project_id, owner="worker-1", lease=LEASE)

    assert await repo.grant_attempts(job.id, owner="worker-1", max_attempts=7) is False
    assert await repo.grant_attempts(job.id, owner="worker-1", max_attempts=2) is False

    record = await repo.get(job.id)
    assert record is not None
    assert record.max_attempts == 7


async def test_grant_attempts_refuses_a_lease_it_does_not_hold(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    job = await repo.enqueue(_request(project_id, max_attempts=1))
    await repo.claim(project_id, owner="worker-1", lease=LEASE)

    assert await repo.grant_attempts(job.id, owner="worker-2", max_attempts=9) is False

    record = await repo.get(job.id)
    assert record is not None
    assert record.max_attempts == 1


async def test_park_sets_awaiting_human_and_releases_lease(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    job = await repo.enqueue(_request(project_id))
    await repo.claim(project_id, owner="worker-1", lease=LEASE)

    ok = await repo.park(job.id, owner="worker-1")

    assert ok is True
    record = await repo.get(job.id)
    assert record is not None
    assert record.state is JobState.AWAITING_HUMAN
    assert record.lease_owner is None
    assert record.attempts == 0

    # A parked job is not claimable -- it is not 'ready'.
    assert await repo.claim(project_id, owner="worker-2", lease=LEASE) is None


async def test_defer_capacity_releases_lease_without_consuming_attempt(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    job = await repo.enqueue(_request(project_id))
    await repo.claim(project_id, owner="worker-1", lease=LEASE)
    retry_at = datetime(2026, 8, 14, 20, 10, tzinfo=UTC)

    assert await repo.defer(
        job.id,
        owner="worker-1",
        retry_at=retry_at,
        error={"class": "capacity", "detail": "window exhausted"},
    )
    record = await repo.get(job.id)
    assert record is not None
    assert record.state is JobState.READY
    assert record.attempts == 0
    assert record.run_after == retry_at
    assert record.last_error == {"class": "capacity", "detail": "window exhausted"}


async def test_reap_reclaims_expired_leases(migrated_pool: asyncpg.Pool, project_id: UUID) -> None:
    repo = PostgresJobRepository(migrated_pool)
    job = await repo.enqueue(_request(project_id))
    await repo.claim(project_id, owner="worker-1", lease=timedelta(seconds=-1))

    reclaimed = await repo.reap()

    assert reclaimed == 1
    record = await repo.get(job.id)
    assert record is not None
    assert record.state is JobState.READY
    assert record.lease_owner is None


async def test_dependency_gating_blocks_claim_until_dependency_succeeds(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    upstream = await repo.enqueue(_request(project_id, subject="upstream"))
    downstream = await repo.enqueue(
        _request(project_id, subject="downstream", depends_on=(upstream.id,))
    )

    # Only the upstream job is claimable; downstream must never be offered.
    first_claim = await repo.claim(project_id, owner="worker-1", lease=LEASE)
    assert first_claim is not None
    assert first_claim.id == upstream.id

    second_claim = await repo.claim(project_id, owner="worker-1", lease=LEASE)
    assert second_claim is None

    await repo.ack(upstream.id, owner="worker-1")

    third_claim = await repo.claim(project_id, owner="worker-1", lease=LEASE)
    assert third_claim is not None
    assert third_claim.id == downstream.id


async def test_get_returns_none_for_unknown_job(migrated_pool: asyncpg.Pool) -> None:
    repo = PostgresJobRepository(migrated_pool)
    assert await repo.get(uuid4()) is None


async def test_queue_depth_counts_jobs_by_state(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    j1 = await repo.enqueue(_request(project_id, subject="a"))
    j2 = await repo.enqueue(_request(project_id, subject="b"))
    await repo.enqueue(_request(project_id, subject="c", max_attempts=1))

    await repo.claim(project_id, owner="w1", lease=LEASE)
    await repo.ack(j1.id, owner="w1")

    await repo.claim(project_id, owner="w1", lease=LEASE)
    await repo.nack(j2.id, owner="w1", error={"msg": "fail"})

    depths = await repo.queue_depth(project_id)
    assert depths[JobState.SUCCEEDED] == 1
    assert depths[JobState.READY] >= 1
    assert all(isinstance(v, int) for v in depths.values())


async def test_queue_depth_returns_all_zeros_for_empty_project(
    migrated_pool: asyncpg.Pool,
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    depths = await repo.queue_depth(uuid4())
    assert all(v == 0 for v in depths.values())
    assert set(depths.keys()) == set(JobState)


async def test_assign_engine_records_selection_on_leased_job(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    await repo.enqueue(_request(project_id))
    job = await repo.claim(project_id, owner="w1", lease=LEASE)
    assert job is not None

    ok = await repo.assign_engine(job.id, owner="w1", engine_id=EngineId.CLAUDELOOP)

    assert ok is True
    fetched = await repo.get(job.id)
    assert fetched is not None
    assert fetched.assigned_engine == "claudeloop"


async def test_assign_engine_refuses_wrong_owner(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    await repo.enqueue(_request(project_id))
    job = await repo.claim(project_id, owner="w1", lease=LEASE)
    assert job is not None

    ok = await repo.assign_engine(job.id, owner="somebody-else", engine_id=EngineId.GPTOSSLOOP)

    assert ok is False
    fetched = await repo.get(job.id)
    assert fetched is not None
    assert fetched.assigned_engine is None


async def test_assign_engine_refuses_unleased_job(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    job = await repo.enqueue(_request(project_id))

    ok = await repo.assign_engine(job.id, owner="w1", engine_id=EngineId.CLAUDELOOP)

    assert ok is False


async def test_count_unsettled_scopes_by_cycle_phase_and_terminal_states(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    settled = await repo.enqueue(_request(project_id, subject="done-item"))
    open_job = await repo.enqueue(_request(project_id, subject="open-item"))
    await repo.enqueue(_request(project_id, subject="other-cycle", cycle=2))
    await repo.enqueue(
        _request(project_id, subject="other-phase", phase=Phase.REVIEW, kind="review.demo")
    )

    claimed = await repo.claim(project_id, owner="w1", lease=LEASE)
    assert claimed is not None and claimed.id == settled.id
    # A leased job still counts as unsettled.
    assert await repo.count_unsettled(project_id, cycle=1, phase=Phase.BUILD) == 2
    await repo.ack(settled.id, owner="w1")

    assert await repo.count_unsettled(project_id, cycle=1, phase=Phase.BUILD) == 1
    assert (
        await repo.count_unsettled(project_id, cycle=1, phase=Phase.BUILD, exclude=open_job.id) == 0
    )


async def test_count_unsettled_treats_failed_as_settled(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    failing = await repo.enqueue(_request(project_id, subject="failing-item", max_attempts=1))

    claimed = await repo.claim(project_id, owner="w1", lease=LEASE)
    assert claimed is not None and claimed.id == failing.id
    await repo.nack(failing.id, owner="w1", error={"class": "work", "detail": "x"})

    failed = await repo.get(failing.id)
    assert failed is not None and failed.state is JobState.FAILED
    assert await repo.count_unsettled(project_id, cycle=1, phase=Phase.BUILD) == 0


# --- enqueue_batch: the fan-out is one transaction (#265) ---


async def _dependencies(pool: asyncpg.Pool, job_id: UUID) -> set[UUID]:
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT depends_on_job_id FROM job_dependency WHERE job_id = $1", job_id
        )
    return {row["depends_on_job_id"] for row in rows}


async def _count_keys(pool: asyncpg.Pool, project_id: UUID, keys: list[str]) -> dict[str, int]:
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT idempotency_key, count(*) AS n FROM job
            WHERE project_id = $1 AND idempotency_key = ANY($2::text[])
            GROUP BY idempotency_key
            """,
            project_id,
            keys,
        )
    return {row["idempotency_key"]: row["n"] for row in rows}


def _plan(project_id: UUID) -> list[EnqueueRequest]:
    return [
        _request(project_id, subject="skeleton"),
        _request(project_id, subject="item-2", depends_on_keys=("key-skeleton",)),
        _request(project_id, subject="item-3", depends_on_keys=("key-skeleton", "key-item-2")),
    ]


async def test_enqueue_batch_commits_every_request_with_its_key_dependencies(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)

    skeleton, item_2, item_3 = await repo.enqueue_batch(_plan(project_id))

    assert [job.payload["subject"] for job in (skeleton, item_2, item_3)] == [
        "skeleton",
        "item-2",
        "item-3",
    ]
    assert await _dependencies(migrated_pool, skeleton.id) == set()
    assert await _dependencies(migrated_pool, item_2.id) == {skeleton.id}
    assert await _dependencies(migrated_pool, item_3.id) == {skeleton.id, item_2.id}

    # The edges gate the queue exactly as id-named ones do.
    first = await repo.claim(project_id, owner="w1", lease=LEASE)
    assert first is not None and first.id == skeleton.id
    assert await repo.claim(project_id, owner="w1", lease=LEASE) is None


async def test_a_crash_mid_batch_commits_nothing_and_a_replay_makes_one_job_per_item(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    plan = _plan(project_id)
    keys = [request.idempotency_key for request in plan]
    # Two rows are written inside the transaction, then the third request
    # blows up before its INSERT -- a worker dying mid-fan-out.
    poisoned = [*plan[:2], _request(project_id, subject="item-3", payload={"x": object()})]

    with pytest.raises(StatementError, match="not JSON serializable"):
        await repo.enqueue_batch(poisoned)
    assert await _count_keys(migrated_pool, project_id, keys) == {}

    first = await repo.enqueue_batch(plan)
    replayed = await repo.enqueue_batch(plan)

    assert await _count_keys(migrated_pool, project_id, keys) == dict.fromkeys(keys, 1)
    assert [job.id for job in replayed] == [job.id for job in first]
    assert await _dependencies(migrated_pool, first[2].id) == {first[0].id, first[1].id}


async def test_enqueue_batch_rolls_back_when_a_key_names_no_job(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    # A dependency listed AFTER its dependent is not visible yet: the batch is
    # processed in order, and a key that resolves to nothing undoes it all.
    out_of_order = [
        _request(project_id, subject="skeleton"),
        _request(project_id, subject="item-2", depends_on_keys=("key-item-3",)),
        _request(project_id, subject="item-3"),
    ]

    with pytest.raises(LookupError, match="'key-item-3'"):
        await repo.enqueue_batch(out_of_order)

    assert await repo.list_for_cycle(project_id, cycle=1, kind="build.implement") == ()


async def test_depends_on_keys_resolve_against_jobs_already_committed(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    upstream = await repo.enqueue(_request(project_id, subject="upstream"))

    (batched,) = await repo.enqueue_batch(
        [_request(project_id, subject="batched", depends_on_keys=("key-upstream",))]
    )
    single = await repo.enqueue(
        _request(project_id, subject="single", depends_on_keys=("key-upstream",))
    )

    assert await _dependencies(migrated_pool, batched.id) == {upstream.id}
    assert await _dependencies(migrated_pool, single.id) == {upstream.id}


async def test_enqueue_with_a_key_that_names_no_job_inserts_nothing(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)

    with pytest.raises(LookupError, match="neither an earlier request"):
        await repo.enqueue(_request(project_id, depends_on_keys=("key-ghost",)))

    assert await repo.list_for_cycle(project_id, cycle=1, kind="build.implement") == ()


async def test_list_for_cycle_scopes_by_project_cycle_and_kind_oldest_first(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    first = await repo.enqueue(_request(project_id, subject="first"))
    second = await repo.enqueue(_request(project_id, subject="second"))
    await repo.enqueue(_request(project_id, subject="other-cycle", cycle=2))
    await repo.enqueue(_request(project_id, subject="other-kind", kind="build.verify"))
    claimed = await repo.claim(project_id, owner="w1", lease=LEASE)
    assert claimed is not None

    listed = await repo.list_for_cycle(project_id, cycle=1, kind="build.implement")

    assert [job.id for job in listed] == [first.id, second.id]
    assert await repo.list_for_cycle(uuid4(), cycle=1, kind="build.implement") == ()


async def _another_project(pool: asyncpg.Pool, name: str) -> UUID:
    async with pool.acquire() as conn:
        pid = await conn.fetchval(
            "INSERT INTO project (name, repo_path, config) VALUES ($1, $2, $3::jsonb) RETURNING id",
            name,
            f"/srv/{name}",
            "{}",
        )
    return UUID(str(pid))


async def test_claimable_projects_is_empty_when_nothing_is_claimable(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    assert await PostgresJobRepository(migrated_pool).claimable_projects() == ()


async def test_claimable_projects_orders_projects_by_their_next_job_in_claim_order(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    """#1189: a worker serving every project takes the fleet's next job first. Each project
    is listed once, at the place its own head job holds in the claim's ORDER BY."""
    repo = PostgresJobRepository(migrated_pool)
    urgent = await _another_project(migrated_pool, "urgent")
    await repo.enqueue(_request(project_id, subject="a"))
    await repo.enqueue(_request(project_id, subject="b"))
    head = await repo.enqueue(_request(urgent, subject="c"))
    async with migrated_pool.acquire() as conn:
        await conn.execute("UPDATE job SET priority = 5 WHERE id = $1", head.id)

    assert await repo.claimable_projects() == (urgent, project_id)


async def test_claimable_projects_skips_work_the_claim_would_refuse(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    """The same filter as the claim: not due, blocked on a dependency, or not ready is
    never listed, so a listed project is one whose claim can succeed."""
    repo = PostgresJobRepository(migrated_pool)
    later = await _another_project(migrated_pool, "later")
    blocked = await _another_project(migrated_pool, "blocked")
    await repo.enqueue(
        _request(later, subject="later", run_after=datetime.now(UTC) + timedelta(hours=1))
    )
    await repo.enqueue(_request(blocked, subject="first"))
    await repo.enqueue(_request(blocked, subject="second", depends_on_keys=("key-first",)))
    first = await repo.claim(blocked, owner="w", lease=LEASE)
    assert first is not None

    assert await repo.claimable_projects() == ()


async def test_a_listed_project_is_claimed_through_the_one_claim(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    job = await repo.enqueue(_request(project_id))

    (listed,) = await repo.claimable_projects()
    claimed = await repo.claim(listed, owner="worker-1", lease=LEASE)

    assert claimed is not None and claimed.id == job.id
    assert await repo.claimable_projects() == ()


async def test_recover_leased_scopes_to_one_project_or_takes_all(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    async with migrated_pool.acquire() as conn:
        other = await conn.fetchval(
            "INSERT INTO project (name, repo_path, config) VALUES ('other', '/tmp/other', '{}') "
            "RETURNING id"
        )
    for subject in ("a1", "a2"):
        await repo.enqueue(_request(project_id, subject))
    await repo.enqueue(_request(other, "b1"))
    for owner, project in (("w1", project_id), ("w2", project_id), ("w3", other)):
        leased = await repo.claim(project, owner=owner, lease=LEASE)
        assert leased is not None
        await repo.assign_engine(leased.id, owner=owner, engine_id=EngineId.CLAUDELOOP)

    assert await repo.count_leased(None) == 3
    assert await repo.count_leased(project_id) == 2
    assert await repo.recover_leased(project_id) == 2
    assert await repo.count_leased(None) == 1
    assert await repo.recover_leased(None) == 1
    assert await repo.recover_leased(None) == 0

    async with migrated_pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM job")
    assert {
        (r["state"], r["lease_owner"], r["lease_expires_at"], r["assigned_engine"]) for r in rows
    } == {("ready", None, None, None)}


async def test_two_concurrent_claims_take_one_job_once(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    await repo.enqueue(_request(project_id))

    claimed = await asyncio.gather(
        repo.claim(project_id, owner="a", lease=LEASE),
        PostgresJobRepository(migrated_pool).claim(project_id, owner="b", lease=LEASE),
    )

    assert sorted(job is None for job in claimed) == [False, True]


async def test_a_stale_owner_cannot_settle(migrated_pool: asyncpg.Pool, project_id: UUID) -> None:
    repo = PostgresJobRepository(migrated_pool)
    await repo.enqueue(_request(project_id))
    job = await repo.claim(project_id, owner="a", lease=LEASE)
    assert job is not None

    assert await repo.ack(job.id, owner="b") is False

    held = await repo.get(job.id)
    assert held is not None
    assert (held.state, held.lease_owner) == (JobState.LEASED, "a")


async def test_nack_at_the_bound_fails_the_job(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    await repo.enqueue(_request(project_id, max_attempts=1))
    job = await repo.claim(project_id, owner="a", lease=LEASE)
    assert job is not None

    assert await repo.nack(job.id, owner="a", error={"why": "boom"}) is True

    failed = await repo.get(job.id)
    assert failed is not None
    assert failed.state is JobState.FAILED


async def test_reap_counts_the_leases_it_returned(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    for subject in ("one", "two"):
        await repo.enqueue(_request(project_id, subject=subject))
        assert await repo.claim(project_id, owner="a", lease=timedelta(seconds=-1)) is not None

    assert await repo.reap() == 2


async def _events(pool: asyncpg.Pool, project_id: UUID) -> list[LedgerEvent]:
    return list(await PostgresLedgerRepository(pool).all_for_project(project_id))


async def _of(pool: asyncpg.Pool, project_id: UUID, kind: EventKind) -> list[LedgerEvent]:
    return [e for e in await _events(pool, project_id) if e.kind is kind]


class _FailingAppender:
    """An appender whose append always fails (implements `EventAppenderInterface`)."""

    async def append(self, conn: object, draft: LedgerEventDraft) -> LedgerEvent:
        raise RuntimeError("ledger down")


async def test_enqueue_ledgers_one_job_enqueued_and_a_replay_ledgers_none(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)

    first = await repo.enqueue(_request(project_id))
    again = await repo.enqueue(_request(project_id))

    assert again.id == first.id
    (event,) = await _of(migrated_pool, project_id, EventKind.JOB_ENQUEUED)
    assert event.job_id == first.id
    assert event.payload["depends_on"] == []


async def test_a_rolled_back_batch_ledgers_nothing(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)

    with pytest.raises(LookupError):
        await repo.enqueue_batch(
            [
                _request(project_id, "a"),
                _request(project_id, "b"),
                _request(project_id, "c", depends_on_keys=("nowhere",)),
            ]
        )

    assert await _events(migrated_pool, project_id) == []


async def test_claim_ledgers_job_claimed_with_owner_and_attempt(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    job = await repo.enqueue(_request(project_id))

    await repo.claim(project_id, owner="w1", lease=LEASE)

    (event,) = await _of(migrated_pool, project_id, EventKind.JOB_CLAIMED)
    assert event.job_id == job.id
    assert (event.payload["owner"], event.payload["attempts"]) == ("w1", 1)


async def test_ack_ledgers_job_succeeded_once(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    job = await repo.enqueue(_request(project_id))
    await repo.claim(project_id, owner="w1", lease=LEASE)

    assert await repo.ack(job.id, owner="w1") is True
    assert await repo.ack(job.id, owner="w1") is False

    (event,) = await _of(migrated_pool, project_id, EventKind.JOB_SUCCEEDED)
    assert event.payload["owner"] == "w1"


async def test_a_stale_owner_ack_ledgers_nothing(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    job = await repo.enqueue(_request(project_id))
    await repo.claim(project_id, owner="w1", lease=LEASE)

    assert await repo.ack(job.id, owner="w2") is False

    assert await _of(migrated_pool, project_id, EventKind.JOB_SUCCEEDED) == []
    held = await repo.get(job.id)
    assert held is not None and held.state is JobState.LEASED


async def test_a_failed_append_rolls_the_claim_back(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    job = await PostgresJobRepository(migrated_pool).enqueue(_request(project_id))
    repo = PostgresJobRepository(migrated_pool, events=_FailingAppender())

    with pytest.raises(RuntimeError):
        await repo.claim(project_id, owner="w1", lease=LEASE)

    untouched = await repo.get(job.id)
    assert untouched is not None
    assert (untouched.state, untouched.attempts) == (JobState.READY, 0)


async def _leased(repo: PostgresJobRepository, project_id: UUID) -> JobRecord:
    await repo.enqueue(_request(project_id))
    job = await repo.claim(project_id, owner="w1", lease=LEASE)
    assert job is not None
    return job


ERROR: dict[str, object] = {"class": "Boom", "detail": "it broke"}


async def test_a_heartbeat_ledgers_one_renewal_dated_at_the_renewal(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    job = await _leased(repo, project_id)

    assert await repo.heartbeat(job.id, owner="w1", lease=LEASE)

    (event,) = await _of(migrated_pool, project_id, EventKind.JOB_LEASE_RENEWED)
    after = await repo.get(job.id)
    assert after is not None and after.lease_expires_at is not None
    assert event.produced_at == after.lease_expires_at - LEASE


async def test_a_refused_heartbeat_ledgers_nothing(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    job = await _leased(repo, project_id)

    assert not await repo.heartbeat(job.id, owner="other", lease=LEASE)

    assert await _of(migrated_pool, project_id, EventKind.JOB_LEASE_RENEWED) == []


async def test_a_nack_below_the_bound_ledgers_a_retryable_failure(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    job = await _leased(repo, project_id)

    assert await repo.nack(job.id, owner="w1", error=ERROR)

    (event,) = await _of(migrated_pool, project_id, EventKind.JOB_ATTEMPT_FAILED)
    assert (event.payload["final"], event.payload["state"]) == (False, "ready")
    assert event.payload["error"] == ERROR


async def test_a_nack_at_the_bound_ledgers_a_final_failure(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    await repo.enqueue(replace(_request(project_id), max_attempts=1))
    job = await repo.claim(project_id, owner="w1", lease=LEASE)
    assert job is not None

    assert await repo.nack(job.id, owner="w1", error=ERROR)

    (event,) = await _of(migrated_pool, project_id, EventKind.JOB_ATTEMPT_FAILED)
    assert (event.payload["final"], event.payload["state"]) == (True, "failed")


async def test_a_replayed_nack_ledgers_nothing(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    job = await _leased(repo, project_id)

    assert await repo.nack(job.id, owner="w1", error=ERROR)
    assert not await repo.nack(job.id, owner="w1", error=ERROR)

    assert len(await _of(migrated_pool, project_id, EventKind.JOB_ATTEMPT_FAILED)) == 1


async def test_a_defer_ledgers_its_retry_time_and_error(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    job = await _leased(repo, project_id)
    retry_at = job.run_after + timedelta(hours=1)

    assert await repo.defer(job.id, owner="w1", retry_at=retry_at, error=ERROR)
    assert not await repo.defer(job.id, owner="w1", retry_at=retry_at, error=ERROR)

    (event,) = await _of(migrated_pool, project_id, EventKind.JOB_DEFERRED)
    assert event.payload["retry_at"] == retry_at.isoformat()
    assert event.payload["error"] == ERROR


async def test_a_park_ledgers_job_parked(migrated_pool: asyncpg.Pool, project_id: UUID) -> None:
    repo = PostgresJobRepository(migrated_pool)
    job = await _leased(repo, project_id)

    assert await repo.park(job.id, owner="w1")
    assert not await repo.park(job.id, owner="w1")

    (event,) = await _of(migrated_pool, project_id, EventKind.JOB_PARKED)
    assert event.payload["state"] == "awaiting_human"


async def test_a_widening_grant_ledgers_and_a_narrowing_one_does_not(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    job = await _leased(repo, project_id)

    assert await repo.grant_attempts(job.id, owner="w1", max_attempts=job.max_attempts + 1)
    assert not await repo.grant_attempts(job.id, owner="w1", max_attempts=1)

    (event,) = await _of(migrated_pool, project_id, EventKind.JOB_ATTEMPTS_GRANTED)
    assert event.payload["max_attempts"] == job.max_attempts + 1


async def test_reap_ledgers_who_held_each_expired_lease(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    await repo.enqueue(_request(project_id))
    job = await repo.claim(project_id, owner="w1", lease=timedelta(seconds=-1))
    assert job is not None and job.lease_expires_at is not None

    assert await repo.reap() == 1

    (event,) = await _of(migrated_pool, project_id, EventKind.JOB_LEASE_EXPIRED)
    assert event.job_id == job.id
    assert event.payload["expired_owner"] == "w1"
    assert event.payload["expired_at"] == job.lease_expires_at.isoformat()


async def test_reap_ledgers_a_parked_and_a_readied_job_with_their_states(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    await repo.enqueue(_request(project_id, "spent", max_attempts=1))
    await repo.enqueue(_request(project_id, "fresh"))
    for owner in ("w1", "w2"):
        assert await repo.claim(project_id, owner=owner, lease=timedelta(seconds=-1))

    assert await repo.reap() == 2

    events = await _of(migrated_pool, project_id, EventKind.JOB_LEASE_EXPIRED)
    assert sorted(str(e.payload["state"]) for e in events) == ["awaiting_human", "ready"]


async def test_reap_with_nothing_expired_ledgers_nothing(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)

    assert await repo.reap() == 0

    assert await _of(migrated_pool, project_id, EventKind.JOB_LEASE_EXPIRED) == []


async def test_a_live_lease_is_neither_reaped_nor_ledgered(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    await _leased(repo, project_id)

    assert await repo.reap() == 0

    assert await _of(migrated_pool, project_id, EventKind.JOB_LEASE_EXPIRED) == []


async def test_a_waiting_jobs_payload_can_be_replaced_and_a_running_ones_cannot(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    job = await repo.enqueue(_request(project_id, "replace-payload"))

    assert await repo.replace_payload(job.id, {"a": 1})
    claimed = await repo.claim(project_id, owner="w", lease=timedelta(seconds=30))
    assert claimed is not None and claimed.payload == {"a": 1}
    assert not await repo.replace_payload(job.id, {"a": 2})
