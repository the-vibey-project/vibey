# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.models.phase_distribution import PhaseDistribution
    from vibey.domain.engine.models.phase_timeline import PhaseTimeline


@runtime_checkable
class PhaseDistributionProjectionInterface(Protocol):
    """Folds many timelines, or many projects' ledgers, into one distribution per phase."""

    def distribute(self, timelines: Sequence[PhaseTimeline]) -> tuple[PhaseDistribution, ...]: ...

    def of_ledgers(
        self, ledgers: Sequence[Sequence[LedgerEvent]]
    ) -> tuple[PhaseDistribution, ...]: ...
