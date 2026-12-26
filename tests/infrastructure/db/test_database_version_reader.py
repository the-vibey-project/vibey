# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The reader asks a real PostgreSQL through the family's ORM (#456)."""

import asyncio
import os

from vibey.infrastructure.engine.services import orm_database_version_reader as reader


async def test_orm_reader_reads_the_server_version() -> None:
    dsn = os.environ["VIBEY_TEST_DATABASE_URL"]
    version = await asyncio.wait_for(reader.OrmDatabaseVersionReader().version(dsn), 10)
    assert version.split(".")[0].isdigit()
