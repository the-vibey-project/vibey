# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LedgerAnnouncements` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class LedgerAnnouncementsInterface(Protocol):
    async def start(self) -> None: ...

    async def stop(self) -> None: ...

    def subscribe(self, project_id: UUID) -> Iterator[asyncio.Queue[int]]:
        """A queue woken with the new seq whenever `project_id`'s ledger grows."""
        ...
