# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Sequence

from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.phase_distribution import PhaseDistribution
from vibey.domain.engine.models.phase_timeline import PhaseTimeline
from vibey.domain.engine.services.distribution import Distribution
from vibey.domain.engine.services.interfaces.phase_distribution_projection_interface import (
    PhaseDistributionProjectionInterface,
)
from vibey.domain.engine.services.interfaces.phase_timing_projection_interface import (
    PhaseTimingProjectionInterface,
)
from vibey.domain.engine.services.phase_support import StoredPhase


class PhaseDistributionProjection(PhaseDistributionProjectionInterface):
    """Folds many timelines into one `PhaseDistribution` per phase. Pure."""

    def __init__(self, *, timing: PhaseTimingProjectionInterface | None = None) -> None:
        from vibey.domain.engine.services.phase_timing import PhaseTiming

        if timing is None:
            timing = PhaseTiming.phase_timing()
        self._timing = timing

    def distribute(self, timelines: Sequence[PhaseTimeline]) -> tuple[PhaseDistribution, ...]:
        seconds: dict[StoredPhase, list[float]] = {}
        dollars: dict[StoredPhase, list[float]] = {}
        unmeasured: dict[StoredPhase, int] = {}
        for timeline in timelines:
            for total in timeline.totals:
                seconds.setdefault(total.phase, [])
                dollars.setdefault(total.phase, [])
                unmeasured.setdefault(total.phase, 0)
                if total.measured and total.duration is not None:
                    seconds[total.phase].append(total.duration.total_seconds())
                    dollars[total.phase].append(total.spend.dollars)
                else:
                    unmeasured[total.phase] += 1
        return tuple(
            PhaseDistribution(
                phase=phase,
                seconds=Distribution.of(seconds[phase]),
                dollars=Distribution.of(dollars[phase]),
                unmeasured=unmeasured[phase],
            )
            for phase in sorted(seconds, key=self._order)
        )

    def of_ledgers(self, ledgers: Sequence[Sequence[LedgerEvent]]) -> tuple[PhaseDistribution, ...]:
        return self.distribute(tuple(self._timing.project(events) for events in ledgers))

    @staticmethod
    def _order(phase: StoredPhase) -> tuple[int, int, str]:
        from vibey.domain.engine.services.phase_timing import PhaseTiming

        if isinstance(phase, Phase):
            return (0, PhaseTiming._PHASE_INDEX[phase], "")
        return (1, 0, phase.value)
