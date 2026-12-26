# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `FleetLedgerProject` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class FleetLedgerProjectInterface(Protocol):
    """The project the ledger files fleet-wide measurements under."""

    @property
    def project_id(self) -> UUID: ...

    async def ensure(self) -> UUID:
        """The project's id, with its row in place."""
        ...
