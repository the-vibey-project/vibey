# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from uuid import UUID

from vibey.domain.engine.services.phase_support import StoredPhase


@dataclass(frozen=True, slots=True)
class ProjectRecord:
    """A project row. `phase` is read forward-compatibly (vibey#287): a phase a
    newer vibey added comes back as an `UnrecognizedPhase`, and a worker that meets
    one declines the project rather than guessing what the phase means."""

    project_id: UUID
    name: str
    repo_path: Path
    phase: StoredPhase
    cycle: int
    max_cycles: int
    config: Mapping[str, object]
    created_at: datetime
    updated_at: datetime
