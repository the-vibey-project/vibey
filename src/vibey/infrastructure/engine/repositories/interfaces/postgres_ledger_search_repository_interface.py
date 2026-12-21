# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresLedgerSearchRepository` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.ledger_search_result import LedgerSearchResult
    from vibey.domain.engine.services.interfaces.ledger_query_interface import LedgerQueryInterface


@runtime_checkable
class PostgresLedgerSearchRepositoryInterface(Protocol):
    async def search(self, project_id: UUID, query: LedgerQueryInterface) -> LedgerSearchResult: ...
