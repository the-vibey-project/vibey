# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.abandonment_report import AbandonmentReport


@runtime_checkable
class ProjectAbandonmentInterface(Protocol):
    """The operator's clean exit for a project that is not going to finish."""

    async def preview(
        self, project_id: UUID, *, reason: str, by: str | None = ...
    ) -> AbandonmentReport:
        """A dry run: checks what the real run checks, and writes nothing."""
        ...

    async def abandon(
        self, project_id: UUID, *, reason: str, by: str | None = ...
    ) -> AbandonmentReport:
        """Abandons the project. `by` names who, for the record -- a label, not an
        authority -- and defaults to the account running the command, which is recorded
        beside it. Raises `InvalidAbandonment` before anything is written for a reason
        or label that cannot be recorded."""
        ...
