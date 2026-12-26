# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `MeasureCommand` offers; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class MeasureCommandInterface(Protocol):
    async def render(
        self,
        *,
        kind: str | None,
        name: str | None,
        project: UUID | None,
        limit: int,
        as_json: bool = False,
    ) -> list[str]: ...

    async def ingest(
        self,
        logs: Sequence[Path],
        *,
        out: Callable[[str], object],
        err: Callable[[str], object],
    ) -> int: ...

    def harness_log(self) -> Path | None: ...
