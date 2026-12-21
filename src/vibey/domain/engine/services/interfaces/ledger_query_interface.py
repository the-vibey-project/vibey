# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.actor import Actor


@runtime_checkable
class LedgerQueryInterface(Protocol):
    """What to look for in one project's ledger. Criteria combine with AND."""

    event_id: UUID | None

    digest: str | None

    actor: Actor | None

    since: datetime | None

    until: datetime | None

    kinds: frozenset[Any]

    text: str | None

    limit: int
