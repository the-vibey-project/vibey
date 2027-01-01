# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Contract of `PlanCommand`."""

from typing import Protocol
from uuid import UUID


class PlanCommandInterface(Protocol):
    async def show(self, project_id: UUID) -> None: ...

    async def remove_dependency(self, project_id: UUID, item: str, dependency: str) -> None: ...

    async def set_command(self, project_id: UUID, item: str, number: int, command: str) -> None: ...
