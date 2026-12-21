# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class PlannedNotice:
    """A notice a dry-run reminder sweep would have sent."""

    project_id: UUID
    gate_id: UUID
    gate_kind: str
    notice: int
    waited_seconds: float
