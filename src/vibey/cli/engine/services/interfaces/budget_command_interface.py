# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class BudgetCommandInterface(Protocol):
    """Runs `vibey budget`, `budget set` and `budget clear` through the one budget
    service."""

    async def show(self, project_id: UUID | None, *, all_projects: bool, as_json: bool) -> None:
        """`project_id`, or the latest project -- or, with `all_projects`, every one."""
        ...

    async def set(
        self,
        project_id: UUID | None,
        *,
        max_dollars: float | None,
        max_turns: int | None,
        by: str | None,
    ) -> None:
        """Exits 2, changing nothing, for a value that is not a cap."""
        ...

    async def clear(
        self, project_id: UUID | None, *, dollars: bool, turns: bool, both: bool, by: str | None
    ) -> None:
        """Exits 2, changing nothing, when no cap is named."""
        ...
