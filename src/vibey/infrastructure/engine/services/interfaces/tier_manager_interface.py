# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.models.tier_config import TierConfig


@runtime_checkable
class TierManagerInterface(Protocol):
    def reconcile_tiers(self, project_id: UUID, config: TierConfig) -> tuple[int, int]: ...

    def get_event(self, project_id: UUID, seq: int) -> LedgerEvent | None: ...

    def get_range(self, project_id: UUID, from_seq: int, to_seq: int) -> Sequence[LedgerEvent]: ...
