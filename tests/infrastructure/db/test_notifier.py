# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import asyncio
from datetime import timedelta
from typing import Any
from uuid import UUID

import asyncpg
import pytest
from sqlalchemy.pool import NullPool

from vibey.application.engine.services.interfaces.job_ready_notifier_interface import (
    JobReadyNotifierInterface,
)
from vibey.infrastructure.bootstrap.services.async_engine_factory import AsyncEngineFactory
from vibey.infrastructure.engine.repositories.interfaces.postgres_job_ready_notifier_interface import (
    PostgresJobReadyNotifierInterface,
)
from vibey.infrastructure.engine.repositories.postgres_job_ready_notifier import (
    PostgresJobReadyNotifier,
)


@pytest.fixture
def notifier(database_url: str) -> PostgresJobReadyNotifier:
    return PostgresJobReadyNotifier(database_url)


async def test_wait_for_job_ready_returns_true_when_notified(
    migrated_pool: asyncpg.Pool, project_id: UUID, notifier: PostgresJobReadyNotifier
) -> None:
    await notifier.connect()
    try:
        wait_task = asyncio.ensure_future(
            notifier.wait_for_job_ready(project_id, timeout=timedelta(seconds=5))
        )
        await asyncio.sleep(0.05)  # let the LISTEN register before we NOTIFY

        async with migrated_pool.acquire() as conn:
            await conn.execute(f"NOTIFY vibey_job_ready, '{project_id}'")

        result = await asyncio.wait_for(wait_task, timeout=2.0)
        assert result is True
    finally:
        await notifier.close()


async def test_wait_for_job_ready_falls_back_to_timeout_when_not_notified(
    migrated_pool: asyncpg.Pool, project_id: UUID, notifier: PostgresJobReadyNotifier
) -> None:
    await notifier.connect()
    try:
        result = await notifier.wait_for_job_ready(project_id, timeout=timedelta(milliseconds=50))
        assert result is False
    finally:
        await notifier.close()


async def test_close_without_connect_is_a_no_op(notifier: PostgresJobReadyNotifier) -> None:
    assert await notifier.close() is None
    assert notifier._conn is None


async def test_on_notify_skips_already_done_future(notifier: PostgresJobReadyNotifier) -> None:
    loop = asyncio.get_running_loop()
    fut: asyncio.Future[bool] = loop.create_future()
    fut.set_result(False)

    key = "already-done-project"
    notifier._waiters[key] = [fut]
    notifier._on_notify(None, 0, "vibey_job_ready", key)

    assert fut.result() is False
    assert key not in notifier._waiters


async def test_notify_for_a_different_project_does_not_wake_this_waiter(
    migrated_pool: asyncpg.Pool, project_id: UUID, notifier: PostgresJobReadyNotifier
) -> None:
    other_project_id = UUID(int=project_id.int ^ 1)
    await notifier.connect()
    try:
        wait_task = asyncio.ensure_future(
            notifier.wait_for_job_ready(project_id, timeout=timedelta(milliseconds=200))
        )
        await asyncio.sleep(0.05)

        async with migrated_pool.acquire() as conn:
            await conn.execute(f"NOTIFY vibey_job_ready, '{other_project_id}'")

        result = await wait_task
        assert result is False
    finally:
        await notifier.close()


async def test_waiting_for_any_project_wakes_on_every_projects_notification(
    migrated_pool: asyncpg.Pool, project_id: UUID, notifier: PostgresJobReadyNotifier
) -> None:
    """#1189: a worker serving every project waits under no project and is woken by any."""
    other_project_id = UUID(int=project_id.int ^ 1)
    await notifier.connect()
    try:
        wait_task = asyncio.ensure_future(
            notifier.wait_for_job_ready(None, timeout=timedelta(seconds=5))
        )
        await asyncio.sleep(0.05)

        async with migrated_pool.acquire() as conn:
            await conn.execute(f"NOTIFY vibey_job_ready, '{other_project_id}'")

        assert await asyncio.wait_for(wait_task, timeout=2.0) is True
    finally:
        await notifier.close()


async def test_waiting_for_any_project_falls_back_to_the_timeout(
    migrated_pool: asyncpg.Pool, notifier: PostgresJobReadyNotifier
) -> None:
    await notifier.connect()
    try:
        assert await notifier.wait_for_job_ready(None, timeout=timedelta(milliseconds=50)) is False
        assert notifier._waiters == {}
    finally:
        await notifier.close()


class RecordingEngines(AsyncEngineFactory):
    """The family's factory, recording what it was asked to build."""

    def __init__(self) -> None:
        super().__init__()
        self.asked: list[tuple[str, dict[str, Any]]] = []

    def create(self, dsn: str, **options: Any) -> Any:
        self.asked.append((dsn, options))
        return super().create(dsn, **options)


async def test_the_listen_connection_comes_from_the_family_factory(
    migrated_pool: asyncpg.Pool, project_id: UUID, database_url: str
) -> None:
    engines = RecordingEngines()
    notifier = PostgresJobReadyNotifier(database_url, engines=engines)
    await notifier.connect()
    try:
        assert engines.asked == [(database_url, {"poolclass": NullPool})]
        wait_task = asyncio.ensure_future(
            notifier.wait_for_job_ready(project_id, timeout=timedelta(seconds=5))
        )
        await asyncio.sleep(0.05)
        async with migrated_pool.acquire() as conn:
            await conn.execute(f"NOTIFY vibey_job_ready, '{project_id}'")
        assert await asyncio.wait_for(wait_task, timeout=2.0) is True
    finally:
        await notifier.close()


async def test_close_releases_the_connection_and_the_engine(
    migrated_pool: asyncpg.Pool, project_id: UUID, notifier: PostgresJobReadyNotifier
) -> None:
    await notifier.connect()
    await notifier.close()
    assert (notifier._conn, notifier._listener, notifier._engine) == (None, None, None)
    await notifier.close()

    wait_task = asyncio.ensure_future(
        notifier.wait_for_job_ready(project_id, timeout=timedelta(milliseconds=300))
    )
    await asyncio.sleep(0.05)
    async with migrated_pool.acquire() as conn:
        await conn.execute(f"NOTIFY vibey_job_ready, '{project_id}'")
    assert await wait_task is False


def test_the_notifier_is_its_declared_contract(notifier: PostgresJobReadyNotifier) -> None:
    assert isinstance(notifier, PostgresJobReadyNotifierInterface)
    assert isinstance(notifier, JobReadyNotifierInterface)
