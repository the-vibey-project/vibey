# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.ledger_search_result import LedgerSearchResult
    from vibey.domain.engine.services.interfaces.ledger_query_interface import LedgerQueryInterface


@runtime_checkable
class LedgerSearchInterface(Protocol):
    """Searches one project's ledger, or every project's (sub-doctrine 7.a, the
    searchable ledger).

    Every criterion is applied by the store, limit included -- a search never
    loads the whole project ledger to filter it afterwards, which is what
    `LedgerReader.all_for_project` is for and what a search must not become.
    """

    async def search(self, project_id: UUID, query: LedgerQueryInterface) -> LedgerSearchResult:
        """The most recent `query.limit` matches, oldest first, and whether
        older matches were left out."""
        ...

    async def search_all(self, query: LedgerQueryInterface) -> LedgerSearchResult:
        """The most recent `query.limit` matches across every project this deployment
        holds, oldest first, and whether older matches were left out (7.a). Newest is by
        `produced_at`, then project id ascending, then `seq`."""
        ...
