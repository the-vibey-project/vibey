# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DeployPlanPresenter` offers; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class DeployPlanPresenterInterface(Protocol):
    def lines(
        self, project_name: str, job_id: UUID, plan: Mapping[str, object] | None
    ) -> list[str]: ...
