# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `CliProjectLifecycle` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class CliProjectLifecycleInterface(Protocol):
    async def create(
        self,
        name: str,
        intake: str,
        *,
        build: bool = False,
        checks: Sequence[str] = (),
        plan: Mapping[str, object] | None = None,
    ) -> Mapping[str, object]: ...

    async def skip_design(
        self,
        project_id: UUID,
        *,
        checks: Sequence[str] = (),
        plan: Mapping[str, object] | None = None,
        by: str,
    ) -> Mapping[str, object]: ...

    async def start_work(self, project_id: UUID) -> Mapping[str, object]: ...

    async def pause_work(self, project_id: UUID) -> Mapping[str, object]: ...

    async def abandon(
        self, project_id: UUID, reason: str, *, by: str, dry_run: bool
    ) -> Mapping[str, object]: ...
