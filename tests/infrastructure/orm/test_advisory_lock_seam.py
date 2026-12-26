# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The advisory lock holds an autocommit connection of the ORM seam (#602; no database)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import uuid4

import pytest
from sqlalchemy import BigInteger
from sqlalchemy.dialects import postgresql

from tests.fakes.orm import FakeConnection, FakeOrm, FakeResult
from vibey.infrastructure.engine.repositories.postgres_advisory_lock import PostgresAdvisoryLock


class ReturningOrm(FakeOrm):
    """Counts the autocommit connections handed back."""

    returned = 0

    @asynccontextmanager
    async def autocommit(self) -> AsyncIterator[FakeConnection]:
        try:
            yield self.connection
        finally:
            self.returned += 1


async def test_a_held_lock_keeps_its_connection_until_release() -> None:
    orm = ReturningOrm(FakeResult(scalar=True), FakeResult(scalar=True))
    lock = PostgresAdvisoryLock(orm)
    project_id = uuid4()

    assert await lock.try_acquire(project_id, 1) is True
    assert orm.returned == 0
    await lock.release(project_id, 1)
    assert orm.returned == 1

    taken, given = (
        statement.compile(dialect=postgresql.dialect())  # type: ignore[attr-defined]
        for statement in orm.connection.statements
    )
    assert "pg_try_advisory_lock" in str(taken)
    assert "pg_advisory_unlock" in str(given)
    for compiled in (taken, given):
        (bind,) = set(compiled.binds.values())  # listed under two names
        assert isinstance(bind.type, BigInteger)
        assert bind.value == PostgresAdvisoryLock.lock_key(project_id, 1)


async def test_a_refused_lock_hands_the_connection_straight_back() -> None:
    orm = ReturningOrm(FakeResult(scalar=False))

    assert await PostgresAdvisoryLock(orm).try_acquire(uuid4(), 1) is False
    assert orm.returned == 1


async def test_a_failing_unlock_still_returns_the_connection() -> None:
    class Broken(FakeResult):
        def scalar(self) -> object:
            raise RuntimeError("unlock failed")

    orm = ReturningOrm(FakeResult(scalar=True), Broken())
    lock = PostgresAdvisoryLock(orm)
    project_id = uuid4()
    await lock.try_acquire(project_id, 1)

    with pytest.raises(RuntimeError, match="unlock failed"):
        await lock.release(project_id, 1)
    assert orm.returned == 1
