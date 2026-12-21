# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime, timedelta

from vibey.domain.engine.services.phase_spend import PhaseSpend
from vibey.domain.engine.services.phase_support import StoredPhase


@dataclass(frozen=True, slots=True)
class PhaseVisit:
    """One stay in one phase. See ``PhaseVisitInterface``."""

    cycle: int
    phase: StoredPhase
    entered_seq: int
    entered_at: datetime
    entry_observed: bool
    left_seq: int | None
    left_at: datetime | None
    spend: PhaseSpend

    def __post_init__(self) -> None:
        if (self.left_seq is None) != (self.left_at is None):
            raise ValueError("a visit is left at a seq and a time together, or not at all")

    @property
    def duration(self) -> timedelta | None:
        """``left_at - entered_at``, floored at zero. None while open."""
        from vibey.domain.engine.services.phase_timing import PhaseTiming

        if self.left_at is None:
            return None
        return max(self.left_at - self.entered_at, PhaseTiming._NO_DURATION)

    @property
    def clock_skewed(self) -> bool:
        """The recorded clocks put the leaving before the entering."""
        return self.left_at is not None and self.left_at < self.entered_at

    @property
    def measured(self) -> bool:
        """Closed, observably entered, and not clock-skewed."""
        return self.left_at is not None and self.entry_observed and not self.clock_skewed
