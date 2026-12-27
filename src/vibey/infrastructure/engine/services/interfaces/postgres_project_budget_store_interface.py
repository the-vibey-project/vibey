# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.project_budget_store_interface import (
    ProjectBudgetStoreInterface,
)


@runtime_checkable
class PostgresProjectBudgetStoreInterface(ProjectBudgetStoreInterface, Protocol):
    """Changes a project's caps and appends their `BudgetCapChanged` events in one
    transaction, under a lock on the project's row."""
