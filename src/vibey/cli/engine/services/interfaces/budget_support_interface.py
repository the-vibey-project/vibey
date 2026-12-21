# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `BudgetSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.cli.engine.services.interfaces.budget_command_interface import BudgetCommandInterface
    from vibey.cli.engine.services.interfaces.budget_presenter_interface import (
        BudgetPresenterInterface,
    )


@runtime_checkable
class BudgetSupportInterface(Protocol):
    @classmethod
    def budget_presenter(cls) -> BudgetPresenterInterface: ...

    @classmethod
    def budget(cls) -> BudgetCommandInterface: ...

    @staticmethod
    def budget_show(project_id: Any = ..., all_projects: bool = ..., as_json: bool = ...) -> None:
        """Show the caps, this cycle's spend against them, and every change to the caps."""
        ...

    @staticmethod
    def budget_set(
        project_id: Any = ...,
        max_cycle_dollars: float | None = ...,
        max_cycle_turns: int | None = ...,
        by: Any = ...,
    ) -> None:
        """Add or change a cap."""
        ...

    @staticmethod
    def budget_clear(
        project_id: Any = ...,
        dollars: bool = ...,
        turns: bool = ...,
        both: bool = ...,
        by: Any = ...,
    ) -> None:
        """Remove a cap: the project is uncapped for it, as if it had never been set."""
        ...

    @staticmethod
    def budget_no_cap(project_id: Any = ..., by: Any = ..., toml: Path = ...) -> None:
        """Declare no cap for ULTRA runs: two warnings and a typed phrase, in a terminal on the host (sub-doctrine 8.b). Withdrawn by `vibey budget cap`."""
        ...

    @staticmethod
    def budget_cap(project_id: Any = ..., by: Any = ..., toml: Path = ...) -> None:
        """Withdraw the no-cap declaration: one action, binding at the next ULTRA pass."""
        ...
