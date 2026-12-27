# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.withheld_reason import WithheldReason
from vibey.domain.engine.services.interfaces.trim_counts_interface import TrimCountsInterface
from vibey.domain.engine.services.publication_policy import PublicationPolicy


@dataclass(frozen=True, slots=True)
class PublicationDecision:
    """What the policy did with one event."""

    record: LedgerEvent | None
    withheld: WithheldReason | None
    trim: TrimCountsInterface = PublicationPolicy.no_trim()
