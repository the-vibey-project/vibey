# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LedgerSearchCompiler` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.ledger_query_interface import LedgerQueryInterface


@runtime_checkable
class LedgerSearchCompilerInterface(Protocol):
    def compile(
        self,
        project_id: UUID | None,
        query: LedgerQueryInterface,
        *,
        fetch: int,
        events: Any = None,
    ) -> Any:
        """A SQLAlchemy `Select` of at most `fetch` events, newest first, from `events`
        (the `event` table when None)."""
        ...

    @staticmethod
    def contains_pattern(needle: str) -> str:
        """An `ILIKE` pattern matching `needle` anywhere, every character literal."""
        ...
