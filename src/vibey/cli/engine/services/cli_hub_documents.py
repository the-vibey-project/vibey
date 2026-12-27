# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING
from uuid import UUID

from vibey.application.engine.contracts.gate_answer_outcome import GateAnswerOutcome
from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.application.engine.contracts.project_budget import ProjectBudget
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.contracts.queue_entry import QueueEntry
from vibey.application.engine.models.hub_service_interface_support import HubDocument
from vibey.cli.engine.services.budget_support import BudgetSupport
from vibey.cli.engine.services.gates import Gates
from vibey.cli.engine.services.interfaces.budget_presenter_interface import BudgetPresenterInterface
from vibey.cli.engine.services.interfaces.cli_hub_documents_interface import (
    CliHubDocumentsInterface,
)
from vibey.cli.engine.services.interfaces.gates_presenter_interface import GatesPresenterInterface
from vibey.cli.engine.services.interfaces.ledger_search_presenter_interface import (
    LedgerSearchPresenterInterface,
)
from vibey.cli.engine.services.interfaces.projects_presenter_interface import (
    ProjectsPresenterInterface,
)
from vibey.cli.engine.services.interfaces.queue_presenter_interface import QueuePresenterInterface
from vibey.cli.engine.services.ledger_search_support import LedgerSearchSupport
from vibey.cli.engine.services.projects import Projects
from vibey.cli.engine.services.queue_support import QueueSupport
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.ledger_search_result import (
    LedgerSearchResult,
)
from vibey.domain.engine.models.priority_change import (
    PriorityChange,
)

if TYPE_CHECKING:
    pass


class CliHubDocuments(CliHubDocumentsInterface):
    """The hub's documents, from the presenters the CLI's `--json` prints through.

    Declared by `HubDocumentsInterface` (application/hub/interfaces)."""

    def __init__(
        self,
        *,
        projects: ProjectsPresenterInterface = Projects.projects_presenter(),
        gates: GatesPresenterInterface = Gates.gates_presenter(),
        budget: BudgetPresenterInterface = BudgetSupport.budget_presenter(),
        queue: QueuePresenterInterface = QueueSupport.queue_presenter(),
        ledger: LedgerSearchPresenterInterface = LedgerSearchSupport.presenter(),
    ) -> None:
        self._projects = projects
        self._gates = gates
        self._budget = budget
        self._queue = queue
        self._ledger = ledger

    def projects(
        self, projects: Sequence[ProjectRecord], open_gates: Mapping[UUID, int]
    ) -> HubDocument:
        return json.loads(self._projects.projects_json(projects, open_gates))

    def gates(self, gates: Sequence[HumanGateRecord], names: Mapping[UUID, str]) -> HubDocument:
        return json.loads(self._gates.gates_json(gates, names))

    def answered(self, outcome: GateAnswerOutcome) -> HubDocument:
        record = outcome.record
        return {
            "gate_id": str(record.gate_id),
            "project_id": str(record.project_id),
            "kind": record.kind,
            "answer": dict(record.answer) if record.answer is not None else None,
            "answered_by": record.answered_by,
            "answered_at": record.answered_at.isoformat() if record.answered_at else None,
            "request_id": record.answer_request_id,
            "replayed": outcome.replayed,
        }

    def budget(self, budget: ProjectBudget) -> HubDocument:
        return self._budget.document(budget)

    def queue(self, project_id: UUID, entries: Sequence[QueueEntry]) -> HubDocument:
        return json.loads(self._queue.entries_json(project_id, entries))

    def bumped(self, change: PriorityChange) -> HubDocument:
        return json.loads(self._queue.change_json(change))

    def ledger(self, project_id: UUID, result: LedgerSearchResult) -> HubDocument:
        return json.loads(self._ledger.machine(project_id, result))

    def events(self, project_id: UUID, events: Sequence[LedgerEvent]) -> HubDocument:
        return {
            "project_id": str(project_id),
            "events": [self._ledger.record(event) for event in events],
            "last_seq": events[-1].seq if events else None,
        }
