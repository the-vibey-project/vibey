# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from uuid import UUID

from vibey.domain.engine.models.phase import Phase


@dataclass(frozen=True, slots=True)
class PriorityContext:
    """Where a request is recorded: the project it names, filed under the project's
    current cycle and phase, and who asked."""

    project_id: UUID
    cycle: int
    phase: Phase
    requested_by: str
