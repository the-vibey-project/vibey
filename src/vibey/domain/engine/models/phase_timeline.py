# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.phase_total import PhaseTotal
from vibey.domain.engine.models.phase_visit import PhaseVisit
from vibey.domain.engine.models.unattributed_spend import UnattributedSpend


@dataclass(frozen=True, slots=True)
class PhaseTimeline:
    """The projection's result. See ``PhaseTimelineInterface``."""

    visits: tuple[PhaseVisit, ...]
    totals: tuple[PhaseTotal, ...]
    unattributed: tuple[UnattributedSpend, ...]
    turn_caveat: str
