# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Engine-level failover's seams (ADR-0070): the store that appends its three trusted
kinds, and the service that decides with them.

Mirrors `vibey/application/engine_failover.py` (ADR-0016). Interfaces declare; they
never consume.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.event_kind import EventKind


@runtime_checkable
class FailoverEventStoreInterface(Protocol):
    """Appends one trusted failover event."""

    async def record(
        self, project_id: UUID, kind: EventKind, payload: Mapping[str, object], *, at: datetime
    ) -> None: ...
