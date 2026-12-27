# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class PostgresDesignLedgerInterface(Protocol):
    async def append(self, *args: object, **kwargs: object) -> None: ...

    async def all_for_project(self, project_id: object) -> tuple[object, ...]: ...
