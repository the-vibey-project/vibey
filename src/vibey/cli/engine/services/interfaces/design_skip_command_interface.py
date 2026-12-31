# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DesignSkipCommand` offers; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class DesignSkipCommandInterface(Protocol):
    async def skip(
        self,
        project_id: UUID,
        *,
        checks: Sequence[str],
        plan: Path | None,
        dry_run: bool,
        by: str | None,
    ) -> None: ...
