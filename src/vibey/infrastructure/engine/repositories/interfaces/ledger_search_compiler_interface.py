# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LedgerSearchCompiler` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.ledger_query_interface import LedgerQueryInterface
    from vibey.infrastructure.engine.models.search_statement import SearchStatement


@runtime_checkable
class LedgerSearchCompilerInterface(Protocol):
    def compile(
        self, project_id: UUID | None, query: LedgerQueryInterface, *, fetch: int
    ) -> SearchStatement: ...

    @staticmethod
    def contains_pattern(needle: str) -> str:
        """An `ILIKE` pattern matching `needle` anywhere, every character literal."""
        ...
