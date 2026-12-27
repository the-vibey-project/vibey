# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from uuid import UUID

from vibey.application.engine.contracts.planned_notice import PlannedNotice
from vibey.domain.engine.services.gate_notice import GateNotice


@dataclass(frozen=True, slots=True)
class GateReminderReport:
    """What one reminder sweep found and did.

    ``waiting`` counts the open gates the sweep looked at. ``sent`` holds every notice it
    attempted, each recorded as delivered or undeliverable -- in a dry run, nothing, and
    ``planned`` holds what it would have attempted. ``unreadable`` names every project whose
    notices or configuration could not be read: nothing was sent for those, and a sweep
    with any of them is not ``ok`` (10.f, 10.g).
    """

    project_id: UUID | None
    dry_run: bool
    waiting: int = 0
    sent: tuple[GateNotice, ...] = ()
    planned: tuple[PlannedNotice, ...] = ()
    unreadable: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        return not self.unreadable
