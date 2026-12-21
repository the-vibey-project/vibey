# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import timedelta

from vibey.domain.engine.services.phase_spend import PhaseSpend
from vibey.domain.engine.services.phase_support import StoredPhase


@dataclass(frozen=True, slots=True)
class PhaseTotal:
    """Every visit to one ``(cycle, phase)``. See ``PhaseTotalInterface``."""

    cycle: int
    phase: StoredPhase
    visits: int
    duration: timedelta | None
    measured: bool
    spend: PhaseSpend
