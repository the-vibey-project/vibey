# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.ledger_query_interface import LedgerQueryInterface


@runtime_checkable
class LedgerSearchCommandInterface(Protocol):
    """Builds the query from raw options, then runs it and prints the result."""

    def query(
        self,
        *,
        event_id: UUID | None,
        digest: str | None,
        actor: str | None,
        since: str | None,
        until: str | None,
        kinds: list[str],
        text: str | None,
        limit: int,
    ) -> LedgerQueryInterface:
        """Raises a usage error on anything invalid -- before any I/O."""
        ...

    async def run(
        self,
        project_id: UUID | None,
        query: LedgerQueryInterface,
        *,
        as_json: bool,
        all_projects: bool = False,
    ) -> None:
        """Search `project_id`, the latest project, or every project, and print the result."""
        ...
