# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.ledger_query_interface import LedgerQueryInterface
    from vibey.infrastructure.engine.models.search_statement import SearchStatement


@runtime_checkable
class LedgerSearchCompilerInterface(Protocol):
    """Compiles a ledger query, scoped to one project, to one statement."""

    def compile(
        self, project_id: UUID, query: LedgerQueryInterface, *, fetch: int
    ) -> SearchStatement:
        """Select at most `fetch` events, newest first."""
        ...
