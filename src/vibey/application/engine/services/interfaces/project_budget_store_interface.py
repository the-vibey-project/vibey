# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Project budgets' seams (`vibey budget`): the store that changes a project's caps
atomically with their ledger record, the gates a changed cap waits on, and the one
service every entry point reads and changes a budget through.

Mirrors `vibey/application/project_budget.py` (ADR-0016). Interfaces declare; they
never consume.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.cap_change_outcome import CapChangeOutcome
    from vibey.domain.engine.contracts.cap_request import CapRequest


@runtime_checkable
class ProjectBudgetStoreInterface(Protocol):
    """Changes one project's caps. Reached only through
    `ProjectBudgetServiceInterface`, which checks the request first."""

    async def apply(
        self, project_id: UUID, request: CapRequest, *, by: str, account: str, at: datetime
    ) -> CapChangeOutcome:
        """Locks the project's row, plans `request` against the caps its config holds,
        writes the new caps into the config and appends one `BudgetCapChanged` event per
        changed cap -- in ONE transaction, so a crash leaves the caps and their history
        as they were. A request that changes nothing writes nothing. Raises
        `UnknownProject` for no such project, and `WrongPhase` for a project in a phase
        this vibey does not know, under which it will not record anything."""
        ...
