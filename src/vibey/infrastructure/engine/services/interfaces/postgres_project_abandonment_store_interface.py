# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.project_abandonment_store_interface import (
    ProjectAbandonmentStoreInterface,
)


@runtime_checkable
class PostgresProjectAbandonmentStoreInterface(ProjectAbandonmentStoreInterface, Protocol):
    """Moves a project into abandoned, withdraws its open gates and cancels its unsettled
    jobs in one transaction, under a lock on the project's row."""
