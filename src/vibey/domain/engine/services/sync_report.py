# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.engine.models.sync_state import SyncState
from vibey.domain.engine.services.conflict import Conflict
from vibey.domain.engine.services.interfaces.sync_report_interface import SyncReportInterface


@dataclass(frozen=True)
class SyncReport(SyncReportInterface):
    """What a sync did, or what a status found to do."""

    state: SyncState
    remote: str
    pulled: int = 0
    pushed: bool = False
    to_push: bool = False
    commit: str | None = None
    rows: int = 0
    conflicts: tuple[Conflict, ...] = ()

    def describe(self) -> str:
        at = f" at {self.commit[:12]}" if self.commit else ""
        if self.state is SyncState.CONFLICT:
            return (
                f"{self.remote}: {len(self.conflicts)} conflict(s); nothing was changed at "
                "either end:\n" + "\n".join(f"  {c.describe()}" for c in self.conflicts)
            )
        if self.state is SyncState.IN_SYNC:
            return f"{self.remote}: in sync{at}, {self.rows} row(s)"
        push = "changes here to push" if self.to_push else "nothing to push"
        if self.state is SyncState.SYNCED:
            push = "pushed" if self.pushed else push
            return (
                f"{self.remote}: synced{at}: {self.pulled} row change(s) pulled, {push}; "
                f"{self.rows} row(s)"
            )
        return f"{self.remote}: {self.pulled} row change(s) to pull, {push}; {self.rows} row(s)"
