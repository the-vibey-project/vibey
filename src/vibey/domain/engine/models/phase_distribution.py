# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.services.distribution import Distribution
from vibey.domain.engine.services.phase_support import StoredPhase


@dataclass(frozen=True, slots=True)
class PhaseDistribution:
    """One phase's duration and dollar distributions, and how many of its totals could
    not be sampled."""

    phase: StoredPhase
    seconds: Distribution
    dollars: Distribution
    unmeasured: int
