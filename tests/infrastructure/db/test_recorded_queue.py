# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The queue repositories over PostgreSQL's recorded answers (#437, #438).

Their statements need PostgreSQL to evaluate (`SKIP LOCKED`, recursive closures,
`array_agg`, sequences), so each scenario runs twice: against PostgreSQL, and in the
default tier from the transcript recorded there. Ids, sequence numbers and clocks come
back from the database, so a replay is exact; nothing here generates one.

Module-level test functions rather than a class with an interface beside it (ADR-0016)."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.priority_action import PriorityAction
from vibey.domain.engine.models.priority_context import PriorityContext
from vibey.domain.engine.models.priority_refusal import PriorityRefusal
from vibey.domain.engine.models.reap_action import ReapAction
from vibey.domain.engine.models.reap_condition import ReapCondition
from vibey.domain.engine.models.reap_source import ReapSource
from vibey.domain.engine.models.unknown_job import UnknownJob
from vibey.domain.engine.services.dead_letter import DeadLetter
from vibey.domain.engine.services.reap_verdict import ReapVerdict
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.postgres_job_priority_store import (
    PostgresJobPriorityStore,
)
from vibey.infrastructure.engine.repositories.postgres_job_repository import PostgresJobRepository
from vibey.infrastructure.engine.repositories.postgres_queue_reap_store import (
    PostgresQueueReapStore,
)

LEASE = timedelta(minutes=10)
EXPIRED = timedelta(seconds=-1)
AT = datetime(2026, 9, 24, 12, 0, tzinfo=UTC)
NOBODY = UUID("00000000-0000-4000-8000-000000000001")


def _request(project_id: UUID, subject: str, **overrides: object) -> EnqueueRequest:
    values: dict[str, object] = {
        "project_id": project_id,
        "cycle": 1,
        "phase": Phase.BUILD,
        "kind": "build.implement",
        "idempotency_key": f"key-{subject}",
        "payload": {"subject": subject},
    }
    values.update(overrides)
    return EnqueueRequest(**values)  # type: ignore[arg-type]


async def test_the_queue_moves_a_job_through_every_state(
    sql_orm: PostgresOrmInterface, sql_project_id: UUID
) -> None:
    repo = PostgresJobRepository(sql_orm)
    pid = sql_project_id

    first, second = await repo.enqueue_batch(
        [_request(pid, "a"), _request(pid, "b", depends_on_keys=("key-a",))]
    )
    assert (await repo.enqueue(_request(pid, "a"))).id == first.id
    await repo.enqueue(_request(pid, "c", depends_on=(second.id,), depends_on_keys=("key-a",)))
    with pytest.raises(LookupError, match="neither an earlier"):
        await repo.enqueue(_request(pid, "d", depends_on_keys=("nothing",)))

    assert await repo.claimable_projects() == (pid,)
    claimed = await repo.claim(pid, owner="w1", lease=LEASE)
    assert claimed is not None and claimed.id == first.id
    assert await repo.claim(pid, owner="w2", lease=LEASE) is None
    assert await repo.heartbeat(first.id, owner="w1", lease=LEASE)
    assert await repo.assign_engine(first.id, owner="w1", engine_id=EngineId.CLAUDELOOP)
    assert await repo.grant_attempts(first.id, owner="w1", max_attempts=9)
    assert await repo.count_leased(pid) == 1
    assert await repo.count_leased(None) == 1
    assert await repo.count_unsettled(pid, cycle=1, phase=Phase.BUILD) == 3
    assert await repo.count_unsettled(pid, cycle=1, phase=Phase.BUILD, exclude=first.id) == 2

    assert await repo.nack(first.id, owner="w1", error={"why": "once"})
    assert not await repo.ack(first.id, owner="w1")
    assert await repo.recover_leased(pid) == 0
    assert await repo.recover_leased(None) == 0

    listed = await repo.list_for_cycle(pid, cycle=1, kind="build.implement")
    assert {job.id for job in listed} >= {first.id, second.id}
    depth = await repo.queue_depth(pid)
    assert depth[JobState.READY] == 3
    fetched = await repo.get(first.id)
    assert fetched is not None and fetched.last_error == {"why": "once"}
    assert await repo.get(NOBODY) is None

    # Due before the returned job, whose retry delay is random and may be next to nothing.
    other = await repo.enqueue(_request(pid, "e", run_after=AT))
    held = await repo.claim(pid, owner="w1", lease=LEASE)
    assert held is not None and held.id == other.id
    assert await repo.defer(other.id, owner="w1", retry_at=AT, error={"why": "later"})
    again = await repo.claim(pid, owner="w1", lease=LEASE)
    assert again is not None and again.id == other.id
    assert await repo.park(other.id, owner="w1")
    third = await repo.enqueue(_request(pid, "f", run_after=AT))
    last = await repo.claim(pid, owner="w1", lease=LEASE)
    assert last is not None and last.id == third.id
    assert await repo.ack(third.id, owner="w1")


async def test_a_bump_pulls_its_dependencies_forward_and_is_undone(
    sql_orm: PostgresOrmInterface, sql_project_id: UUID
) -> None:
    repo = PostgresJobRepository(sql_orm)
    store = PostgresJobPriorityStore(sql_orm)
    pid = sql_project_id
    context = PriorityContext(
        project_id=pid, cycle=1, phase=Phase.BUILD, requested_by="operator:adam"
    )
    parent = await repo.enqueue(_request(pid, "parent"))
    child = await repo.enqueue(_request(pid, "child", depends_on=(parent.id,)))

    change = await store.bump(child.id, context=context, at=AT)
    assert [moved.job_id for moved in change.moved] == [parent.id, child.id]
    again = await store.bump(child.id, context=context, at=AT)
    assert again.note == "it is already bumped; nothing moved"
    named = await store.bump(parent.id, context=context, at=AT)
    assert named.moved == ()
    queue = await store.queue(pid)
    assert [entry.job.id for entry in queue] == [parent.id, child.id]
    assert queue[1].waiting_on == (parent.id,)

    undone = await store.unbump(child.id, context=context, at=AT)
    assert {moved.job_id for moved in undone.moved} == {child.id}  # the parent is named
    nothing = await store.unbump(child.id, context=context, at=AT)
    assert nothing.note == "it is not bumped; nothing moved"
    await store.refuse(PriorityRefusal(context, child.id, PriorityAction.BUMP, "no grant"), at=AT)
    with pytest.raises(UnknownJob):
        await store.bump(NOBODY, context=context, at=AT)


async def test_an_expired_lease_is_requeued_then_parked(
    sql_orm: PostgresOrmInterface, sql_project_id: UUID
) -> None:
    repo = PostgresJobRepository(sql_orm)
    store = PostgresQueueReapStore(sql_orm)
    pid = sql_project_id
    await repo.enqueue(_request(pid, "retried"))
    assert await repo.claim(pid, owner="w1", lease=EXPIRED) is not None
    await repo.enqueue(_request(pid, "spent", max_attempts=1))
    assert await repo.claim(pid, owner="w2", lease=EXPIRED) is not None

    preview = await store.preview_leases()
    assert sorted(verdict.action.value for verdict in preview) == sorted(
        [ReapAction.REQUEUE.value, ReapAction.PARK.value]
    )
    assert await repo.reap() == 2
    assert await repo.reap() == 0
    ((found, depth),) = await store.ready_depths()
    assert found == pid and depth.ready == 1
    assert await store.parked_count(f"job:{pid}") == 0


async def test_a_dead_letter_and_a_sighting_are_each_recorded_once(
    sql_orm: PostgresOrmInterface, sql_project_id: UUID
) -> None:
    store = PostgresQueueReapStore(sql_orm)
    pid = sql_project_id
    item = DeadLetter(
        queue="vibey.work.dlq",
        origin_queue="vibey.work",
        reason="rejected",
        message_id="1",
        body="not json",
    )
    park = ReapVerdict(
        subject=item.identity,
        queue=item.queue,
        condition=ReapCondition.DEAD_LETTERED,
        measured=1.0,
        threshold=1.0,
        unit="messages",
        action=ReapAction.PARK,
    )
    assert await store.park_dead_letter(pid, item, park, origin_owned=True) is not None
    assert await store.park_dead_letter(pid, item, park, origin_owned=True) is None
    assert await store.parked_count("vibey.work.dlq") == 1

    stale = ReapVerdict(
        subject="vibey.work",
        queue="vibey.work",
        condition=ReapCondition.STALE_READY,
        measured=1000.0,
        threshold=900.0,
        unit="seconds ready",
        action=ReapAction.SURFACE,
        source=ReapSource.BROKER,
    )
    assert not await store.record_cleared(pid, stale)
    assert await store.record_sighting(pid, stale)
    assert not await store.record_sighting(pid, stale)
    assert [project for project, _ in await store.open_sightings()] == [pid]
    assert await store.record_cleared(pid, stale)
    assert await store.open_sightings() == ()
    with pytest.raises(LookupError, match="no project"):
        await store.record_sighting(NOBODY, stale)
