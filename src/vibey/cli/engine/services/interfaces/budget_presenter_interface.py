# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts behind `vibey budget`.

Mirrors `vibey/cli/budget.py` (ADR-0016). Interfaces declare; they never consume. The
types the seams are declared over are imported under TYPE_CHECKING only.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.budget_change import BudgetChange
    from vibey.application.engine.contracts.project_budget import ProjectBudget


@runtime_checkable
class BudgetPresenterInterface(Protocol):
    """Renders a budget and a change to one: for a person first, a program second."""

    def budget(self, budget: ProjectBudget) -> list[str]:
        """One short plain block: the caps, this cycle's spend against them, whether a
        cap is reached, and the latest change."""
        ...

    def budgets(self, budgets: Sequence[ProjectBudget]) -> list[str]:
        """One block per project, newest first -- or, with none, how to create one."""
        ...

    def document(self, budget: ProjectBudget) -> dict[str, object]:
        """The JSON object a client reads: `project_id`, `name`, `cycle`,
        `caps`, `spend`, `exhausted`, `history` -- a fixed contract."""
        ...

    def budget_json(self, budget: ProjectBudget) -> str: ...

    def budgets_json(self, budgets: Sequence[ProjectBudget]) -> str:
        """An array of `document`s, newest project first."""
        ...

    def change(self, change: BudgetChange) -> list[str]:
        """What changed and who changed it, the budget as it now stands, and any job
        still parked on a budget gate."""
        ...
