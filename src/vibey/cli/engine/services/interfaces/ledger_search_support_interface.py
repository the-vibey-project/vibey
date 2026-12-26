# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LedgerSearchSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.cli.engine.services.interfaces.ledger_search_command_interface import (
        LedgerSearchCommandInterface,
    )
    from vibey.cli.engine.services.interfaces.ledger_search_presenter_interface import (
        LedgerSearchPresenterInterface,
    )
    from vibey.cli.engine.services.interfaces.time_bound_parser_interface import (
        TimeBoundParserInterface,
    )


@runtime_checkable
class LedgerSearchSupportInterface(Protocol):
    @classmethod
    def time_bounds(cls) -> TimeBoundParserInterface: ...

    @classmethod
    def presenter(cls) -> LedgerSearchPresenterInterface: ...

    @classmethod
    def ledger_search_instance(cls) -> LedgerSearchCommandInterface: ...

    @staticmethod
    def ledger_search(
        project_id: UUID | None = ...,
        event_id: UUID | None = ...,
        digest: str | None = ...,
        actor: str | None = ...,
        since: str | None = ...,
        until: str | None = ...,
        kind: list[str] | None = ...,
        text: str | None = ...,
        limit: int = ...,
        as_json: bool = ...,
        all_projects: bool = ...,
    ) -> None:
        """Search the ledger by record id, digest, actor, time, kind, or payload text."""
        ...
