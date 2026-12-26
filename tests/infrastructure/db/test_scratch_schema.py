# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`ScratchSchema` leaves a worker's database as it found it (vibey#1961)."""

import os

import asyncpg
import pytest

from tests.db_roles import TestDatabaseRoles
from tests.support.scratch_schema import ScratchSchema
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport

pytestmark = pytest.mark.integration


def _scratch() -> ScratchSchema:
    return ScratchSchema(
        os.environ["VIBEY_TEST_DATABASE_URL"],
        TestDatabaseRoles.from_environ(os.environ),
        BootstrapSupport.migrations_dir(),
    )


async def _projects_as_the_application() -> int:
    conn = await asyncpg.connect(os.environ["VIBEY_TEST_APP_DATABASE_URL"])
    try:
        return int(await conn.fetchval("SELECT count(*) FROM project"))
    finally:
        await conn.close()


async def test_the_schema_is_empty_inside_and_migrated_and_granted_afterwards() -> None:
    async with _scratch().emptied():
        with pytest.raises(asyncpg.UndefinedTableError):
            await _projects_as_the_application()

    assert await _projects_as_the_application() == 0


async def test_a_block_that_fails_and_leaves_a_broken_schema_is_still_repaired() -> None:
    with pytest.raises(RuntimeError, match="boom"):
        async with _scratch().emptied():
            owner = await asyncpg.connect(os.environ["VIBEY_TEST_DATABASE_URL"])
            try:
                await owner.execute("CREATE TABLE project (not_the_real_one int)")
            finally:
                await owner.close()
            raise RuntimeError("boom")

    assert await _projects_as_the_application() == 0
