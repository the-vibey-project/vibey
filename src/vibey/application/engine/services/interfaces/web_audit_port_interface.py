# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.event_kind import EventKind


@runtime_checkable
class WebAuditPortInterface(Protocol):
    """Where each use is recorded: the named project's ledger, else every project's."""

    async def ready(self, project_id: UUID | None) -> None:
        """Return when a record can be written; raise `UnknownProject` for a project that does
        not exist, or `WebToolUnavailable` when there is no ledger to write it to."""
        ...

    async def record(
        self, kind: EventKind, payload: Mapping[str, object], at: datetime, project_id: UUID | None
    ) -> int:
        """Append the record; the number of ledgers it was written to."""
        ...
