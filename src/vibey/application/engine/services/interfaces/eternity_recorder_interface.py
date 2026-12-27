# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The port a worker tells when ETERNITY backs off, so the ledger keeps it (#1178)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from uuid import UUID

    from vibey.domain.engine.models.eternity_hold import EternityHold


@runtime_checkable
class EternityRecorderInterface(Protocol):
    async def backed_off(self, project_id: UUID, hold: EternityHold, *, owner: str) -> None:
        """Records one back-off decision. Never fails the worker."""
        ...
