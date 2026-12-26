# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class LedgerExportCommandInterface(Protocol):
    """Resolves the project, exports its shard, prints what happened."""

    async def run(self, project_id: UUID, out: Path | None, *, billing: bool = ...) -> None:
        """A usage error without `out` unless billing. Exit 1 for an unknown project, an
        unreadable billing location, or a billing ledger that holds another project."""
        ...
