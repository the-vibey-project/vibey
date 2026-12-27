# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Iterable, Mapping

from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.ultra_state import UltraState
from vibey.domain.engine.models.ultra_verdict import UltraVerdict
from vibey.domain.engine.services.budget_ledger import BudgetLedger
from vibey.domain.engine.services.interfaces.ultra_policy_interface import UltraPolicyInterface
from vibey.domain.engine.services.phase_timing import PhaseTiming
from vibey.domain.engine.services.ultra_pass import UltraPass


class UltraPolicy(UltraPolicyInterface):
    """Reads ULTRA's state from a ledger and decides each pass. Pure."""

    def state(self, events: Iterable[LedgerEvent]) -> UltraState:
        active = False
        no_cap = False
        for event in events:
            if event.provenance is not Provenance.TRUSTED:
                continue
            if event.kind is EventKind.ULTRA_STARTED:
                active = True
            elif event.kind is EventKind.ULTRA_STOPPED:
                active = False
            elif event.kind is EventKind.ULTRA_NO_CAP_CHANGED:
                no_cap = event.payload.get("enabled") is True
        return UltraState(active=active, no_cap_declared=no_cap)

    def decide(self, state: UltraState, budget: BudgetLedger) -> UltraVerdict:
        """Stop first, then the brake, then the cap the run needs; else continue."""
        if not state.active:
            return UltraVerdict.OPERATOR_STOP
        if budget.any_exhausted:
            return UltraVerdict.BUDGET_BRAKE
        if budget.max_dollars is None and not state.no_cap_declared:
            return UltraVerdict.NEEDS_CAP
        return UltraVerdict.CONTINUE

    def effort(self, state: UltraState, ladder_effort: Effort) -> Effort:
        """ULTRA while the run is active; otherwise whatever the ladder said."""
        return Effort.ULTRA if state.active else ladder_effort

    def pass_of(self, work_item_id: str, payload: Mapping[str, object]) -> UltraPass:
        from vibey.domain.engine.services.ultra import Ultra

        raw = payload.get(Ultra.ULTRA_PAYLOAD_KEY)
        number = raw if isinstance(raw, int) and not isinstance(raw, bool) and raw >= 1 else 1
        return UltraPass(work_item_id, number)

    @staticmethod
    def phrase_matches(typed: str) -> bool:
        from vibey.domain.engine.services.ultra import Ultra

        return typed.strip() == Ultra.NO_CAP_PHRASE

    @staticmethod
    def rate_per_hour(events: Iterable[LedgerEvent], engine_id: str | None = None) -> float | None:
        """Measured dollars per hour: recorded spend over the span it was recorded in,
        for one engine or all. `None` when nothing was measured or the span is empty."""
        dollars = 0.0
        first = last = None
        for event in events:
            if engine_id is not None and str(event.engine_id) != engine_id:
                continue
            spend = PhaseTiming.ledger_spend_rule().spend_of(event)
            if spend is None or spend.dollars <= 0:
                continue
            dollars += spend.dollars
            first = event.produced_at if first is None else min(first, event.produced_at)
            last = event.produced_at if last is None else max(last, event.produced_at)
        if first is None or last is None or last <= first:
            return None
        return dollars / ((last - first).total_seconds() / 3600)
