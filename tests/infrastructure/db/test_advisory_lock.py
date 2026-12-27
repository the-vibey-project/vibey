# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""PostgresAdvisoryLock: real cross-connection mutual exclusion, or PostgreSQL's recorded
answers to it."""

from uuid import UUID, uuid4

from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.postgres_advisory_lock import PostgresAdvisoryLock

#: Fixed, so the lock keys a transcript recorded are the keys replay sends (#438).
_PROJECT = UUID("00000000-0000-0000-0000-000000000438")


def test_lock_key_is_stable_and_scoped() -> None:
    project_id = uuid4()
    assert PostgresAdvisoryLock.lock_key(project_id, 1) == PostgresAdvisoryLock.lock_key(
        project_id, 1
    )
    assert PostgresAdvisoryLock.lock_key(project_id, 1) != PostgresAdvisoryLock.lock_key(
        project_id, 2
    )
    assert PostgresAdvisoryLock.lock_key(project_id, 1) != PostgresAdvisoryLock.lock_key(uuid4(), 1)
    # Fits pg's signed bigint.
    assert -(2**63) <= PostgresAdvisoryLock.lock_key(project_id, 1) < 2**63


async def test_two_workers_contend_and_hand_over(sql_orm: PostgresOrmInterface) -> None:
    project_id = _PROJECT
    worker_a = PostgresAdvisoryLock(sql_orm)
    worker_b = PostgresAdvisoryLock(sql_orm)

    assert await worker_a.try_acquire(project_id, 1) is True
    assert await worker_b.try_acquire(project_id, 1) is False

    # A different cycle is a different branch: no contention.
    assert await worker_b.try_acquire(project_id, 2) is True
    await worker_b.release(project_id, 2)

    await worker_a.release(project_id, 1)
    assert await worker_b.try_acquire(project_id, 1) is True
    await worker_b.release(project_id, 1)


async def test_same_instance_reports_contention_not_reentry(
    sql_orm: PostgresOrmInterface,
) -> None:
    project_id = _PROJECT
    lock = PostgresAdvisoryLock(sql_orm)

    assert await lock.try_acquire(project_id, 1) is True
    assert await lock.try_acquire(project_id, 1) is False
    await lock.release(project_id, 1)


async def test_release_without_a_held_lock_is_a_no_op(sql_orm: PostgresOrmInterface) -> None:
    holder = PostgresAdvisoryLock(sql_orm)
    bystander = PostgresAdvisoryLock(sql_orm)
    project_id = _PROJECT
    assert await holder.try_acquire(project_id, 1) is True

    assert await bystander.release(project_id, 1) is None

    assert await bystander.try_acquire(project_id, 1) is False  # still held by the holder
    await holder.release(project_id, 1)
    assert await bystander.try_acquire(project_id, 1) is True
    await bystander.release(project_id, 1)
