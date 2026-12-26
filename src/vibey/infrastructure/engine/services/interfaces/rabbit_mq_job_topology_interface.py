# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The broker objects of the job queue: interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class RabbitMqJobTopologyInterface(Protocol):
    async def declare_base(self) -> None:
        """Declare the exchanges, the dead queue and the wait tiers, once per instance."""
        ...

    def project_arguments(self) -> dict[str, object]:
        """The arguments of a project's queue, a fresh mapping each call."""
        ...

    async def declare_project(self, project_id: UUID) -> str:
        """Declare and bind the project's queue, once per instance, and return its name."""
        ...
