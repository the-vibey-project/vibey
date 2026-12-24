# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The `migrated_pool` fixture is both an asyncpg pool and the ORM seam."""

from sqlalchemy import insert

from tests.infrastructure.db.migrated_database import MigratedDatabase
from vibey.infrastructure.engine.models.project_orm import ProjectOrm
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)


def test_the_fixture_is_the_orm_seam(migrated_pool: MigratedDatabase) -> None:
    assert isinstance(migrated_pool, PostgresOrmInterface)


async def test_the_fixture_is_still_an_asyncpg_pool(migrated_pool: MigratedDatabase) -> None:
    async with migrated_pool.acquire() as conn:
        assert await conn.fetchval("SELECT 1") == 1
    borrowed = await migrated_pool.acquire()
    await migrated_pool.release(borrowed)

    assert await migrated_pool.fetchval("SELECT 2") == 2
    assert [row[0] for row in await migrated_pool.fetch("SELECT 3")] == [3]
    row = await migrated_pool.fetchrow("SELECT 4")
    assert row is not None and row[0] == 4
    assert await migrated_pool.execute("SELECT 5") == "SELECT 1"


async def test_both_ways_in_see_the_same_database_as_the_same_role(
    migrated_pool: MigratedDatabase,
) -> None:
    async with migrated_pool.transaction() as conn:
        await conn.execute(
            insert(ProjectOrm).values(name="both-ways", repo_path="/tmp/both", config={})
        )
    async with migrated_pool.connect() as conn:
        orm_role = (await conn.exec_driver_sql("SELECT current_user")).scalar_one()

    async with migrated_pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM project WHERE name = 'both-ways'") == 1
        assert await conn.fetchval("SELECT current_user") == orm_role
