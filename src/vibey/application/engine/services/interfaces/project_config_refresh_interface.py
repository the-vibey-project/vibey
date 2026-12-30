# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey config refresh`, as the application offers it."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Protocol
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.config_refresh_report import ConfigRefreshReport


class ProjectConfigRefreshInterface(Protocol):
    async def preview(
        self,
        project_id: UUID,
        *,
        declared: Mapping[str, object],
        tables: Sequence[str],
        replan: bool,
    ) -> ConfigRefreshReport:
        """What a refresh would do, with the cycle's spend against its cap."""
        ...

    async def refresh(
        self,
        project_id: UUID,
        *,
        declared: Mapping[str, object],
        tables: Sequence[str],
        replan: bool,
        reason: str,
        by: str | None,
    ) -> ConfigRefreshReport:
        """Do it, carrying the accepted spec into the next cycle first when replanning."""
        ...
