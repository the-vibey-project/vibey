# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.gate_reminder_report import GateReminderReport


@runtime_checkable
class GateReminderInterface(Protocol):
    """Reminds about gates still waiting, on each project's declared schedule."""

    async def run(
        self, project_id: UUID | None = ..., *, dry_run: bool = ...
    ) -> GateReminderReport:
        """One sweep over one project's open gates, or every project's. Each gate gets at
        most one notice: its raise notice when none is on record, else the reminder now
        due. A dry run judges and sends and records nothing."""
        ...

    async def run_if_due(self, project_id: UUID | None) -> GateReminderReport | None:
        """A sweep of `project_id` -- every project's when None -- at most once per
        `[notifications] sweep_interval_seconds` per scope and process; None when it was
        not due."""
        ...
