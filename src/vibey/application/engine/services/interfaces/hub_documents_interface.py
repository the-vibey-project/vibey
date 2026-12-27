# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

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
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.models.ledger_search_result import LedgerSearchResult
    from vibey.domain.engine.models.priority_change import PriorityChange

type HubDocument = object


@runtime_checkable
class HubDocumentsInterface(Protocol):
    """Renders the records the hub reads into the documents the CLI's `--json` prints."""

    def projects(
        self, projects: Sequence[ProjectRecord], open_gates: Mapping[UUID, int]
    ) -> HubDocument:
        """`vibey projects --json`."""
        ...

    def gates(self, gates: Sequence[HumanGateRecord], names: Mapping[UUID, str]) -> HubDocument:
        """`vibey gates --json`."""
        ...

    def answered(self, outcome: GateAnswerOutcome) -> HubDocument:
        """What answering a gate did: the gate as it now stands, and whether it replayed."""
        ...

    def budget(self, budget: ProjectBudget) -> HubDocument:
        """`vibey budget show --json`."""
        ...

    def queue(self, project_id: UUID, entries: Sequence[QueueEntry]) -> HubDocument:
        """`vibey queue list --json`."""
        ...

    def bumped(self, change: PriorityChange) -> HubDocument:
        """`vibey queue bump --json`."""
        ...

    def ledger(self, project_id: UUID, result: LedgerSearchResult) -> HubDocument:
        """`vibey ledger search --json`."""
        ...

    def events(self, project_id: UUID, events: Sequence[LedgerEvent]) -> HubDocument:
        """A page of the live feed: `{"project_id", "events", "last_seq"}`, each event as
        `vibey ledger search --json` carries it."""
        ...
