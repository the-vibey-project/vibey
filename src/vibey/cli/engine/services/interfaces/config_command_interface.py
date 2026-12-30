# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The command `vibey config refresh` runs."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol
from uuid import UUID


class ConfigCommandInterface(Protocol):
    async def refresh(
        self,
        project_id: UUID,
        *,
        tables: Sequence[str],
        replan: bool,
        reason: str,
        by: str | None,
        yes: bool,
        as_json: bool,
    ) -> None:
        """Show what a refresh would do and, with `yes`, do it."""
        ...
