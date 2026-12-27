# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresUltraControlStore` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.event_kind import EventKind


@runtime_checkable
class PostgresUltraControlStoreInterface(Protocol):
    async def record(
        self, project_id: UUID, kind: EventKind, payload: Mapping[str, object], *, at: datetime
    ) -> None: ...
