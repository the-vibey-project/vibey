# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam itself, the job-ready listener and the reachability check, with no server (#437)."""

import asyncio
from datetime import timedelta
from uuid import UUID

import pytest

from tests.fakes.orm import FakeEngines
from vibey.infrastructure.engine.models.unsupported_database_url import UnsupportedDatabaseUrl
from vibey.infrastructure.engine.repositories.postgres_job_ready_notifier import (
    PostgresJobReadyNotifier,
)
from vibey.infrastructure.engine.repositories.postgres_orm import PostgresOrm
from vibey.infrastructure.engine.repositories.postgres_reachability import PostgresReachability

PROJECT = UUID("00000000-0000-4000-8000-000000000001")
CHANNEL = "vibey_job_ready"


class _Guard:
    def install(self, engine: object) -> None:
        self.installed = engine


async def test_the_seam_opens_its_engine_the_way_it_is_asked() -> None:
    engines = FakeEngines()
    engine = engines.create("postgresql://db")
    guard = _Guard()
    orm = PostgresOrm(engine, guard=guard)  # type: ignore[arg-type]

    async with orm.connect() as conn:
        assert conn is engines.connection
    async with orm.transaction() as conn:
        assert conn is engines.connection
    async with orm.autocommit():
        assert engines.connection.options == {"isolation_level": "AUTOCOMMIT"}
    await orm.dispose()

    assert guard.installed is orm.engine is engine
    assert engine.disposed


async def test_the_seam_built_from_a_url_hands_out_sessions_without_connecting() -> None:
    orm = PostgresOrm.from_dsn("postgresql://nobody@127.0.0.1:1/none")

    async with orm.session() as session:
        assert session.bind is orm.engine
    await orm.dispose()


def test_only_an_asyncpg_url_is_a_database() -> None:
    with pytest.raises(UnsupportedDatabaseUrl):
        PostgresOrm.from_dsn("sqlite:///x", engines=FakeEngines())  # type: ignore[arg-type]


async def test_a_notification_wakes_the_waiters_of_its_project_and_of_any() -> None:
    engines = FakeEngines()
    notifier = PostgresJobReadyNotifier("dsn", engines=engines)  # type: ignore[arg-type]
    await notifier.close()
    await notifier.connect()
    notify = engines.connection.driver.listeners[CHANNEL]
    long = timedelta(seconds=5)
    mine = asyncio.ensure_future(notifier.wait_for_job_ready(PROJECT, timeout=long))
    anyone = asyncio.ensure_future(notifier.wait_for_job_ready(None, timeout=long))
    await asyncio.sleep(0)

    notify(None, 1, CHANNEL, str(PROJECT))  # type: ignore[operator]

    assert await mine and await anyone
    assert not await notifier.wait_for_job_ready(PROJECT, timeout=timedelta(0))
    first = asyncio.ensure_future(notifier.wait_for_job_ready(None, timeout=long))
    await asyncio.sleep(0)
    assert not await notifier.wait_for_job_ready(None, timeout=timedelta(0))
    first.cancel()
    await asyncio.gather(first, return_exceptions=True)

    answered = asyncio.get_running_loop().create_future()
    answered.set_result(False)
    notifier._waiters[str(PROJECT)] = [answered]
    notify(None, 1, CHANNEL, str(PROJECT))  # type: ignore[operator]
    assert await answered is False  # an answered waiter is left as it was

    await notifier.close()

    assert engines.connection.driver.listeners == {}
    assert engines.connection.closed and engines.engines[0].disposed


class _Opened:
    closed = False

    async def close(self) -> None:
        self.closed = True


def test_a_database_that_accepts_a_connection_is_reachable() -> None:
    opened = _Opened()

    async def connect(dsn: str, *, timeout: float) -> _Opened:
        return opened

    assert PostgresReachability(connect=connect).check("postgresql://db", timeout=1) is None
    assert opened.closed


@pytest.mark.parametrize(
    "dsn",
    ["postgresql://me:s%40cret@db/x?sslpassword=k1", "postgresql://[broken"],
)
def test_a_refusal_is_said_without_the_secrets(dsn: str) -> None:
    async def connect(dsn: str, *, timeout: float) -> None:
        raise OSError(f"cannot open {dsn} with s@cret and k1")

    said = PostgresReachability(connect=connect).check(dsn, timeout=1)

    assert said is not None and said.startswith("OSError: cannot open <dsn>")
    if "broken" not in dsn:
        assert "s@cret" not in said and "k1" not in said
