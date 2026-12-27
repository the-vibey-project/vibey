# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from uuid import UUID

from vibey.domain.engine.models.ledger_search_result import LedgerSearchResult
from vibey.domain.engine.services.interfaces.ledger_query_interface import LedgerQueryInterface
from vibey.infrastructure.engine.models.event_row_mapper import (
    EventRowMapper,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_ledger_search_repository_interface import (
    PostgresLedgerSearchRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.tiered_event_table_interface import (
    TieredEventTableInterface,
)
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.repositories.ledger_search_repository import LedgerSearchRepository
from vibey.infrastructure.engine.repositories.tiered_event_table import TieredEventTable
from vibey.infrastructure.engine.services.interfaces.ledger_search_compiler_interface import (
    LedgerSearchCompilerInterface,
)


class PostgresLedgerSearchRepository(PostgresLedgerSearchRepositoryInterface):
    """`LedgerSearch` over the Postgres ledger.

    Fetches one row past the limit: that row is how the result can say, honestly,
    that older matches were left out, without a second `count(*)` query.
    """

    def __init__(
        self,
        orm: PostgresOrmInterface,
        *,
        compiler: LedgerSearchCompilerInterface | None = None,
        rows: EventRowMapper = LedgerRepository.event_rows(),
        tiered: TieredEventTableInterface | None = None,
    ) -> None:
        if compiler is None:
            compiler = LedgerSearchRepository.ledger_search_sql()
        self._orm = orm
        self._compiler = compiler
        self._rows = rows
        self._tiered = tiered or TieredEventTable()

    async def search(self, project_id: UUID, query: LedgerQueryInterface) -> LedgerSearchResult:
        return await self._search(project_id, query)

    async def search_all(self, query: LedgerQueryInterface) -> LedgerSearchResult:
        return await self._search(None, query)

    async def _search(
        self, project_id: UUID | None, query: LedgerQueryInterface
    ) -> LedgerSearchResult:
        async with self._orm.connect() as conn:
            events = await self._tiered.events(conn, project_id)
            statement = self._compiler.compile(
                project_id, query, fetch=query.limit + 1, events=events
            )
            newest_first = (await conn.execute(statement)).mappings().all()
        kept = newest_first[: query.limit]
        return LedgerSearchResult(
            events=tuple(self._rows.to_event(dict(row)) for row in reversed(kept)),
            truncated=len(newest_first) > query.limit,
        )
