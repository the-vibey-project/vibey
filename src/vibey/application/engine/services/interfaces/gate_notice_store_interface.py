# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Gate notices' seams: where a notice is recorded, the service that sends and records one,
and the sweep that reminds about gates still waiting.

Mirrors `vibey/application/gate_notices.py` (ADR-0016). Interfaces declare; they never
consume.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    pass


@runtime_checkable
class GateNoticeStoreInterface(Protocol):
    """The ledger side of gate notices. Each record is one transaction with its event."""

    async def record(self, notice: Any) -> bool:
        """Append the notice's `GateNotified` or `GateNoticeUndeliverable` event under its
        project's current cycle and phase -- unless one for the same gate and notice number
        is on record already, whoever wrote it. True when this call recorded it."""
        ...

    async def recorded(self, project_id: UUID) -> Mapping[UUID, frozenset[int]]:
        """Every notice number on record for each of the project's gates, delivered or not.
        A gate with none is absent."""
        ...
