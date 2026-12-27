# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LedgerMediaSpendRecorder` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class LedgerMediaSpendRecorderInterface(Protocol):
    async def record(
        self,
        project_id: UUID,
        cycle: int,
        *,
        key: str,
        dollars: float,
        asset_id: str,
        provider_id: str,
    ) -> None: ...
