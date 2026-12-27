# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from uuid import UUID

from vibey.application.engine.services.interfaces.ledger_snapshot_interface import (
    LedgerSnapshotInterface,
)
from vibey.domain.engine.models.ledger_event import LedgerEvent


class LedgerSnapshot(LedgerSnapshotInterface):
    """One read of a project's ledger, handed to every reader that needs it, so the
    spend and the history of a budget come from the same events.

    Declared by `interfaces/ledger.py::LedgerReader`."""

    def __init__(self, events: tuple[LedgerEvent, ...]) -> None:
        self._events = events

    async def all_for_project(self, project_id: UUID) -> tuple[LedgerEvent, ...]:
        return self._events
