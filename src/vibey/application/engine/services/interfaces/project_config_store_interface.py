# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The stored-settings port: read what a refresh would do, and do it atomically."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.config_refresh_report import ConfigRefreshReport


@runtime_checkable
class ProjectConfigStoreInterface(Protocol):
    async def preview(
        self,
        project_id: UUID,
        *,
        declared: Mapping[str, object],
        tables: Sequence[str],
        replan: bool,
    ) -> ConfigRefreshReport:
        """What a refresh would change and what stands in its way. Writes nothing."""
        ...

    async def refresh(
        self,
        project_id: UUID,
        *,
        declared: Mapping[str, object],
        tables: Sequence[str],
        replan: bool,
        reason: str,
        by: str,
        account: str,
    ) -> ConfigRefreshReport:
        """Judge again under a lock, then write the settings and, with `replan`, cancel
        this cycle's work and enqueue the next cycle's plan -- all or nothing. Raises
        `ConfigRefreshRefused` when something stands in the way."""
        ...

    async def plan_again(
        self, project_id: UUID, *, cycle: int, keep_job_id: UUID, notes: str, by: str
    ) -> tuple[str, ...]:
        """Cancel `cycle`'s work but the job asking, and enqueue the next cycle's plan --
        all or nothing. Returns what stands in the way. Doing nothing and returning
        nothing when the project has already left `cycle`."""
        ...
