# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from uuid import UUID

from vibey.domain.engine.services.engine import StoredEngineId


@dataclass(frozen=True, slots=True)
class RotationCursor:
    """SWRR cursor state for one engine in one project. A cursor a newer vibey
    keeps for an engine this one does not know is read under its stored id
    (vibey#287), left out of selection, and never rewritten."""

    project_id: UUID
    engine_id: StoredEngineId
    current: int
    order: int
