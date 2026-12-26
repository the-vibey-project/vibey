# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from dataclasses import dataclass
from typing import ClassVar
from uuid import UUID

from vibey.domain.engine.models.phase import Phase


@dataclass(frozen=True, slots=True)
class MeasurementScope:
    """The ledger columns a measurement is recorded under."""

    FLEET_PROJECT_ID: ClassVar[UUID] = UUID("c457a9aa-2389-5143-b499-7330040326c8")
    """uuid5(NAMESPACE_URL, 'https://the-vibey-project.github.io/vibey/fleet-ledger'): the
    default of `[measure] fleet_project_id`, the ledger that holds measurements no one
    project owns."""

    project_id: UUID
    cycle: int
    phase: Phase
    job_id: UUID | None = None

    def __post_init__(self) -> None:
        if self.cycle < 1:
            raise ValueError("a measurement's cycle starts at 1")
