# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.services.phase_spend import PhaseSpend
from vibey.domain.engine.services.phase_support import StoredPhase


@dataclass(frozen=True, slots=True)
class UnattributedSpend:
    """Spend no visit could own. See ``UnattributedSpendInterface``."""

    cycle: int
    phase: StoredPhase
    spend: PhaseSpend
