# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Sequence
from dataclasses import replace

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase_timeline import PhaseTimeline
from vibey.domain.engine.models.phase_total import PhaseTotal
from vibey.domain.engine.models.phase_visit import PhaseVisit
from vibey.domain.engine.models.unattributed_spend import UnattributedSpend
from vibey.domain.engine.services.interfaces.ledger_spend_rule_interface import (
    LedgerSpendRuleInterface,
)
from vibey.domain.engine.services.interfaces.phase_timing_projection_interface import (
    PhaseTimingProjectionInterface,
)
from vibey.domain.engine.services.phase_spend import PhaseSpend
from vibey.domain.engine.services.phase_support import StoredPhase
from vibey.domain.engine.services.phase_timing import PhaseTiming


class PhaseTimingProjection(PhaseTimingProjectionInterface):
    """Derives a project's phase timeline from its ledger events."""

    def __init__(
        self,
        *,
        spend_rule: LedgerSpendRuleInterface | None = None,
        turn_caveat: str = PhaseTiming.TURN_EVENT_CAVEAT,
    ) -> None:
        if spend_rule is None:
            spend_rule = PhaseTiming.ledger_spend_rule()
        self._spend_rule = spend_rule
        self._turn_caveat = turn_caveat

    def project(self, events: Sequence[LedgerEvent]) -> PhaseTimeline:
        """The timeline, with ``seq`` -- never ``produced_at`` -- as the order.

        Raises ``ValueError`` if the events belong to more than one project:
        interleaving two projects' transitions would invent visits neither had.
        """
        ordered = sorted(events, key=lambda event: event.seq)
        self._require_one_project(ordered)

        visits: list[PhaseVisit] = []
        latest: dict[tuple[int, StoredPhase], int] = {}
        unattributed: dict[tuple[int, StoredPhase], PhaseSpend] = {}

        if ordered and ordered[0].kind is not EventKind.PHASE_TRANSITIONED:
            self._open(visits, latest, ordered[0], entry_observed=False)

        for event in ordered:
            if event.kind is EventKind.PHASE_TRANSITIONED:
                if visits:
                    visits[-1] = replace(visits[-1], left_seq=event.seq, left_at=event.produced_at)
                self._open(visits, latest, event, entry_observed=True)
                continue
            spend = self._spend_rule.spend_of(event)
            if spend is None:
                continue
            tag = (event.cycle, event.phase)
            index = latest.get(tag)
            if index is None:
                unattributed[tag] = unattributed.get(tag, PhaseTiming.no_spend()).plus(spend)
            else:
                visits[index] = replace(visits[index], spend=visits[index].spend.plus(spend))

        return PhaseTimeline(
            visits=tuple(visits),
            totals=self._totals(visits),
            unattributed=tuple(
                UnattributedSpend(cycle=cycle, phase=phase, spend=spend)
                for (cycle, phase), spend in unattributed.items()
            ),
            turn_caveat=self._turn_caveat,
        )

    @staticmethod
    def _require_one_project(ordered: Sequence[LedgerEvent]) -> None:
        projects = {event.project_id for event in ordered}
        if len(projects) > 1:
            raise ValueError(
                f"phase timing is per project; the events span {len(projects)} projects"
            )

    @staticmethod
    def _open(
        visits: list[PhaseVisit],
        latest: dict[tuple[int, StoredPhase], int],
        event: LedgerEvent,
        *,
        entry_observed: bool,
    ) -> None:
        latest[(event.cycle, event.phase)] = len(visits)
        visits.append(
            PhaseVisit(
                cycle=event.cycle,
                phase=event.phase,
                entered_seq=event.seq,
                entered_at=event.produced_at,
                entry_observed=entry_observed,
                left_seq=None,
                left_at=None,
                spend=PhaseTiming.no_spend(),
            )
        )

    @staticmethod
    def _totals(visits: Sequence[PhaseVisit]) -> tuple[PhaseTotal, ...]:
        grouped: dict[tuple[int, StoredPhase], list[PhaseVisit]] = {}
        for visit in visits:
            grouped.setdefault((visit.cycle, visit.phase), []).append(visit)
        totals: list[PhaseTotal] = []
        for (cycle, phase), group in grouped.items():
            durations = [visit.duration for visit in group]
            closed = [duration for duration in durations if duration is not None]
            spend = PhaseTiming.no_spend()
            for visit in group:
                spend = spend.plus(visit.spend)
            totals.append(
                PhaseTotal(
                    cycle=cycle,
                    phase=phase,
                    visits=len(group),
                    duration=sum(closed, PhaseTiming._NO_DURATION)
                    if len(closed) == len(group)
                    else None,
                    measured=all(visit.measured for visit in group),
                    spend=spend,
                )
            )
        return tuple(totals)
