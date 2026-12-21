# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Iterable
from operator import attrgetter

from vibey.domain.engine.models.cap_history_entry import CapHistoryEntry
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.interfaces.budget_cap_history_interface import (
    BudgetCapHistoryInterface,
)


class BudgetCapHistory(BudgetCapHistoryInterface):
    """Every change to a project's caps, oldest first, read back from its ledger. Pure."""

    def entries(self, events: Iterable[LedgerEvent]) -> tuple[CapHistoryEntry, ...]:
        recorded = sorted(
            (
                event
                for event in events
                if event.kind is EventKind.BUDGET_CAP_CHANGED
                and event.provenance is Provenance.TRUSTED
            ),
            key=attrgetter("seq"),
        )
        return tuple(self._entry(event) for event in recorded)

    @staticmethod
    def _entry(event: LedgerEvent) -> CapHistoryEntry:
        # Read as stored, not re-validated: the record is what was written, and a cap a
        # newer vibey added is still a change someone made (vibey#275's rule for readers).
        by = event.payload.get("by")
        field = event.payload.get("field")
        return CapHistoryEntry(
            at=event.produced_at,
            by=by if isinstance(by, str) else None,
            field=field if isinstance(field, str) else "",
            old=event.payload.get("old"),
            new=event.payload.get("new"),
        )
