# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.models.publication_decision import PublicationDecision
    from vibey.domain.engine.models.publication_outcome import PublicationOutcome
    from vibey.domain.engine.models.publication_rules import PublicationRules


@runtime_checkable
class PublicationPolicyInterface(Protocol):
    """Projects ledger events onto what a public shard may carry."""

    @property
    def rules(self) -> PublicationRules: ...

    def decide(self, event: LedgerEvent) -> PublicationDecision:
        """Withhold the event, or publish what the rules allow of it."""
        ...

    def apply(self, events: Sequence[LedgerEvent]) -> PublicationOutcome:
        """Decide every event and count everything withheld."""
        ...
