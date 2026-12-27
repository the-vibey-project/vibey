# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `CliHubDocuments` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.gate_answer_outcome import GateAnswerOutcome
    from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
    from vibey.application.engine.contracts.project_budget import ProjectBudget
    from vibey.application.engine.contracts.project_record import ProjectRecord
    from vibey.application.engine.contracts.queue_entry import QueueEntry
    from vibey.application.engine.models.hub_service_interface_support import HubDocument
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.models.ledger_search_result import LedgerSearchResult
    from vibey.domain.engine.models.priority_change import PriorityChange


@runtime_checkable
class CliHubDocumentsInterface(Protocol):
    def projects(
        self, projects: Sequence[ProjectRecord], open_gates: Mapping[UUID, int]
    ) -> HubDocument: ...

    def gates(self, gates: Sequence[HumanGateRecord], names: Mapping[UUID, str]) -> HubDocument: ...

    def answered(self, outcome: GateAnswerOutcome) -> HubDocument: ...

    def budget(self, budget: ProjectBudget) -> HubDocument: ...

    def queue(self, project_id: UUID, entries: Sequence[QueueEntry]) -> HubDocument: ...

    def bumped(self, change: PriorityChange) -> HubDocument: ...

    def ledger(self, project_id: UUID, result: LedgerSearchResult) -> HubDocument: ...

    def events(self, project_id: UUID, events: Sequence[LedgerEvent]) -> HubDocument: ...
