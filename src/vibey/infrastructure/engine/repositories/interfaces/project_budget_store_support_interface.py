# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ProjectBudgetStoreSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.repositories.interfaces.budget_cap_draft_builder_interface import (
        BudgetCapDraftBuilderInterface,
    )


@runtime_checkable
class ProjectBudgetStoreSupportInterface(Protocol):
    @classmethod
    def budget_cap_drafts(cls) -> BudgetCapDraftBuilderInterface: ...
