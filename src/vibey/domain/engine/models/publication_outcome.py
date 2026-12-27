# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.withheld_reason import WithheldReason
from vibey.domain.engine.services.interfaces.trim_counts_interface import TrimCountsInterface


@dataclass(frozen=True, slots=True)
class PublicationOutcome:
    """What the policy did with a ledger."""

    records: tuple[LedgerEvent, ...]
    trims: Mapping[UUID, TrimCountsInterface]
    withheld: Mapping[WithheldReason, int]
    trimmed: TrimCountsInterface

    @property
    def events_withheld(self) -> int:
        return sum(self.withheld.values())
