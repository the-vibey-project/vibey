# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.budget_change import BudgetChange
    from vibey.application.engine.contracts.project_budget import ProjectBudget
    from vibey.domain.engine.models.cap_field import CapField


@runtime_checkable
class ProjectBudgetServiceInterface(Protocol):
    """Reads a project's budget the way the brake does, and changes its caps."""

    async def show(self, project_id: UUID) -> ProjectBudget:
        """Raises `UnknownProject` for no such project."""
        ...

    async def show_all(self) -> tuple[ProjectBudget, ...]:
        """Every project's budget, newest project first."""
        ...

    async def set_caps(
        self,
        project_id: UUID,
        *,
        max_dollars: float | None = ...,
        max_turns: int | None = ...,
        by: str | None = ...,
    ) -> BudgetChange:
        """Sets one cap or both. `by` names who is changing it, for the record -- a
        label, not an authority -- and defaults to the account running the command.
        Raises `InvalidBudgetChange` before anything is written for a value that is not
        a cap, for neither cap, or for a label that cannot be recorded."""
        ...

    async def clear_caps(
        self, project_id: UUID, caps: Iterable[CapField], *, by: str | None = ...
    ) -> BudgetChange:
        """Removes caps: the project is uncapped for each, as if never set."""
        ...
