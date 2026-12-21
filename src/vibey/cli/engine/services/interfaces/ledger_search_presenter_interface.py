# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.models.ledger_search_result import LedgerSearchResult


@runtime_checkable
class LedgerSearchPresenterInterface(Protocol):
    """Renders a search result: for a person first, for a program second."""

    def human(self, result: LedgerSearchResult) -> list[str]:
        """One line per event, oldest first, then one line saying what was found."""
        ...

    def machine(self, project_id: UUID, result: LedgerSearchResult) -> str:
        """The same result as a JSON document, every field of every event."""
        ...

    def events_json(self, project_id: UUID, events: Iterable[LedgerEvent]) -> str:
        """`{"project_id": ..., "events": [...]}`, each event as `record` carries it."""
        ...

    @staticmethod
    def record(self, event: LedgerEvent) -> dict[str, object]:
        """One event as `--json` and the hub's live feed both carry it."""
        ...

    def kind_notes(self, kinds: Iterable[Any]) -> list[str]:
        """One line per kind this vibey does not know, saying it is matched
        exactly as written -- the only sign a mistyped `--kind` gives."""
        ...
