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
from vibey.infrastructure.engine.repositories.postgres_project_repository import (
    PostgresProjectRepository,
)


class GateReadersOpener(GateReadersOpenerInterface):
    """Opens the two readers over a pool of their own. Not `build_app`: a doctor run must
    not migrate, start the bus's weekly benchmark, or compose anything else it will not
    use -- it reads two tables and closes."""

    @asynccontextmanager
    async def open(self, dsn: str) -> AsyncIterator[GateReaders]:
        pool = await asyncpg.create_pool(dsn, min_size=1, max_size=2)
        try:
            yield GateReaders(
                gates=PostgresHumanGateRepository(pool),
                projects=PostgresProjectRepository(pool),
            )
        finally:
            await pool.close()
