# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable


@runtime_checkable
class PostgresLedgerRepositoryInterface(Protocol):
    async def append(self, draft: object) -> object: ...

    async def range(
        self, project_id: object, *, from_seq: int, to_seq: int
    ) -> tuple[object, ...]: ...

    async def all_for_project(self, project_id: object) -> tuple[object, ...]: ...

    async def artifacts_of_type(
        self, project_id: object, artifact_types: Sequence[str]
    ) -> tuple[object, ...]: ...

    async def latest_seq(self, project_id: object) -> int: ...
