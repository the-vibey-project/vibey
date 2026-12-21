# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.models.ledger_shard import LedgerShard
    from vibey.domain.engine.models.ledger_event import LedgerEvent


@runtime_checkable
class LedgerExporterInterface(Protocol):
    """Reads one project's ledger and writes the shard the public may see."""

    def shard(
        self, project_id: UUID, project_name: str, events: Sequence[LedgerEvent]
    ) -> LedgerShard:
        """The shard for these events. Pure."""
        ...

    async def export(self, project_id: UUID, project_name: str, out: Path) -> LedgerShard:
        """Read the project's whole ledger, build its shard, and write it to `out`."""
        ...
