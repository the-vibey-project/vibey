# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `transaction()`, `autocommit()` and `connect()` do against a real PostgreSQL."""

from collections.abc import AsyncIterator
from typing import Any

import asyncpg
import pytest
from sqlalchemy import func, insert, select

from vibey.infrastructure.engine.models.project_orm import ProjectOrm
from vibey.infrastructure.engine.repositories.postgres_orm import PostgresOrm


@pytest.fixture
async def orm(migrated_pool: asyncpg.Pool, database_url: str) -> AsyncIterator[PostgresOrm]:
    del migrated_pool  # asked for so that the database is migrated
    built = PostgresOrm.from_dsn(database_url)
    try:
        yield built
    finally:
        await built.dispose()


def _project(name: str) -> Any:
    return insert(ProjectOrm).values(name=name, repo_path=f"/tmp/{name}", config={})


async def _stored(orm: PostgresOrm, name: str) -> int:
    async with orm.connect() as conn:
        counted = select(func.count()).select_from(ProjectOrm).where(ProjectOrm.name == name)
        return int((await conn.execute(counted)).scalar_one())


async def test_transaction_commits_on_a_clean_exit(orm: PostgresOrm) -> None:
    async with orm.transaction() as conn:
        await conn.execute(_project("seam-committed"))

    assert await _stored(orm, "seam-committed") == 1


async def test_transaction_rolls_back_when_the_body_raises(orm: PostgresOrm) -> None:
    with pytest.raises(RuntimeError):
        async with orm.transaction() as conn:
            await conn.execute(_project("seam-rolled-back"))
            raise RuntimeError("stop")

    assert await _stored(orm, "seam-rolled-back") == 0


async def test_autocommit_commits_each_statement_on_its_own(orm: PostgresOrm) -> None:
    with pytest.raises(RuntimeError):
        async with orm.autocommit() as conn:
            await conn.execute(_project("seam-autocommitted"))
            raise RuntimeError("stop")

    assert await _stored(orm, "seam-autocommitted") == 1


async def test_connect_yields_a_connection_with_no_transaction_open(orm: PostgresOrm) -> None:
    async with orm.connect() as conn:
        assert not conn.in_transaction()
        await conn.execute(_project("seam-uncommitted"))

    assert await _stored(orm, "seam-uncommitted") == 0
