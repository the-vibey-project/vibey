# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The real gate readers opener reads over the ORM seam, with no asyncpg pool."""

from uuid import uuid4

from tests.infrastructure.db.migrated_database import MigratedDatabase
from vibey.cli.engine.services.gate_notices_support import GateNoticesSupport


async def test_the_opener_reads_over_the_orm_seam_alone(migrated_pool: MigratedDatabase) -> None:
    dsn = migrated_pool.engine.url.render_as_string(hide_password=False)

    async with GateNoticesSupport.gate_readers().open(dsn) as readers:
        assert await readers.projects.get(uuid4()) is None
        assert await readers.gates.open_all() == ()
