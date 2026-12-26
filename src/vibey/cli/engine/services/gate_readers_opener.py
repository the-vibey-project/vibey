# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import asyncpg

from vibey.cli.engine.models.gate_readers import GateReaders
from vibey.cli.engine.services.interfaces.gate_readers_opener_interface import (
    GateReadersOpenerInterface,
)
from vibey.infrastructure.engine.repositories.postgres_human_gate_repository import (
    PostgresHumanGateRepository,
)
from vibey.infrastructure.engine.repositories.postgres_orm import PostgresOrm
from vibey.infrastructure.engine.repositories.postgres_project_repository import (
    PostgresProjectRepository,
)


class GateReadersOpener(GateReadersOpenerInterface):
    """Opens the two readers over connections of their own. Not `build_app`: a doctor run must
    not migrate, start the bus's weekly benchmark, or compose anything else it will not
    use -- it reads two tables and closes."""

    @asynccontextmanager
    async def open(self, dsn: str) -> AsyncIterator[GateReaders]:
        pool = await asyncpg.create_pool(dsn, min_size=1, max_size=2)
        # The gate reader is on the ORM seam, the project reader not yet (#598).
        orm = PostgresOrm.from_dsn(dsn, pool_size=2)
        try:
            yield GateReaders(
                gates=PostgresHumanGateRepository(orm),
                projects=PostgresProjectRepository(pool),
            )
        finally:
            await orm.dispose()
            await pool.close()
