# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PhaseTiming` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.ledger_spend_rule_interface import (
        LedgerSpendRuleInterface,
    )
    from vibey.domain.engine.services.interfaces.phase_distribution_projection_interface import (
        PhaseDistributionProjectionInterface,
    )
    from vibey.domain.engine.services.interfaces.phase_spend_interface import PhaseSpendInterface
    from vibey.domain.engine.services.interfaces.phase_timing_projection_interface import (
        PhaseTimingProjectionInterface,
    )


@runtime_checkable
class PhaseTimingInterface(Protocol):
    @classmethod
    def no_spend(cls) -> PhaseSpendInterface: ...

    @classmethod
    def ledger_spend_rule(cls) -> LedgerSpendRuleInterface: ...

    @classmethod
    def phase_timing(cls) -> PhaseTimingProjectionInterface: ...

    @classmethod
    def phase_distributions(cls) -> PhaseDistributionProjectionInterface: ...
