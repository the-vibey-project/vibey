# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seam behind the hub's project-lifecycle routes (ADR-0091). Interfaces declare; they never
consume.

The hub owns no write of its own (ADR-0067): starting, pausing, resuming and unwinding a project
are what `vibey new`, `recover`, `retry` and `abandon` already do, so an adapter runs those and
this is what it offers the hub service."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class ProjectLifecycleInterface(Protocol):
    """Starts, pauses, resumes and unwinds projects on this host. Every method raises a
    `LifecycleRefused` subclass (never a bare error) when the host will not or cannot."""

    async def create(
        self,
        name: str,
        intake: str,
        *,
        build: bool = False,
        checks: Sequence[str] = (),
        plan: Mapping[str, object] | None = None,
        no_deploy: bool = False,
    ) -> Mapping[str, object]:
        """Make a folder for `name` where the host allows devices to start projects, create the
        project there with `intake` as what to build, and start its worker. The document is
        `vibey new --json`'s: `project_id`, `name`, `outcome`. `build`, or a `plan`, starts it
        straight in BUILD, as `vibey new --build` and `--plan` do (ADR-0145). `no_deploy`
        finishes it locally without asking about deployment, as `vibey new --no-deploy` does."""
        ...

    async def skip_design(
        self,
        project_id: UUID,
        *,
        checks: Sequence[str] = (),
        plan: Mapping[str, object] | None = None,
        by: str,
    ) -> Mapping[str, object]:
        """Move a project in DESIGN straight to BUILD, as `vibey design skip` does, and start
        its worker; `{"message": ...}`."""
        ...

    async def start_work(self, project_id: UUID) -> Mapping[str, object]:
        """Start, or start again, this project's own worker; `{"message": ...}`."""
        ...

    async def pause_work(self, project_id: UUID) -> Mapping[str, object]:
        """Stop this project's own workers and no one else's, as `vibey recover --project
        --stop-workers` does; `{"message": ...}`."""
        ...

    async def abandon(
        self, project_id: UUID, reason: str, *, by: str, dry_run: bool
    ) -> Mapping[str, object]:
        """Unwind the project for good, recorded under `by` with `reason`; with `dry_run`,
        only what would be cancelled. The document is `vibey abandon --json`'s."""
        ...
