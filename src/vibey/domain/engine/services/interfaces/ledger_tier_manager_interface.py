# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.models.tier_config import TierConfig


@runtime_checkable
class LedgerTierManagerInterface(Protocol):
    """Manages the movement and compression of ledger records across tiers."""

    def reconcile_tiers(self, project_id: UUID, config: TierConfig) -> tuple[int, int]:
        """Move records through tiers based on the config. Returns (raw_count, compressed_count)."""
        ...

    def get_event(self, project_id: UUID, seq: int) -> LedgerEvent | None:
        """Fetch a single event, potentially decompressing it from a lower tier."""
        ...

    def get_range(self, project_id: UUID, from_seq: int, to_seq: int) -> Sequence[LedgerEvent]:
        """Fetch a range of events across tiers losslessly."""
        ...
