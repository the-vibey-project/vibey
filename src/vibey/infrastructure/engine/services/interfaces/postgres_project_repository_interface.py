# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.project_store_interface import (
    ProjectStoreInterface,
)

if TYPE_CHECKING:
    from vibey.application.engine.contracts.project_record import ProjectRecord


@runtime_checkable
class PostgresProjectRepositoryInterface(ProjectStoreInterface, Protocol):
    async def create(self, *args: object, **kwargs: object) -> object:
        """Insert a project in `intake`. A checkout a live project holds (any phase but
        `abandoned`) is refused with `CheckoutHeld`, naming the holder; one whose every
        earlier project was abandoned is free."""
        ...

    async def get_latest(self) -> object: ...

    async def list_all(self) -> tuple[ProjectRecord, ...]:
        """Every project, newest first: `created_at` descending, then id, so the order
        is the same on every read. What `vibey projects` lists."""
        ...
