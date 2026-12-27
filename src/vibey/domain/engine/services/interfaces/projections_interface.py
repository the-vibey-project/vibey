# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Projections` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.cost_report_entry import CostReportEntry
    from vibey.domain.engine.models.decision_log_entry import DecisionLogEntry
    from vibey.domain.engine.models.deltas_report import DeltasReport
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.models.open_items_view import OpenItemsView
    from vibey.domain.engine.models.work_ledger_entry import WorkLedgerEntry


@runtime_checkable
class ProjectionsInterface(Protocol):
    @staticmethod
    def build_open_items(events: Sequence[LedgerEvent]) -> OpenItemsView: ...

    @staticmethod
    def build_decision_log(events: Sequence[LedgerEvent]) -> tuple[DecisionLogEntry, ...]: ...

    @staticmethod
    def build_cost_report(events: Sequence[LedgerEvent]) -> tuple[CostReportEntry, ...]: ...

    @staticmethod
    def build_work_ledger(events: Sequence[LedgerEvent]) -> tuple[WorkLedgerEntry, ...]:
        """Work threads by causing engine run, latest verdict per thread."""
        ...

    @staticmethod
    def build_deltas(events: Sequence[LedgerEvent]) -> DeltasReport:
        """Builds a DeltasReport from ledger events."""
        ...

    @staticmethod
    def answer_why_question(events: Sequence[LedgerEvent], question: str) -> str:
        """Answers developer questions about what was built by reading the ledger."""
        ...
