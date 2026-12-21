# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from vibey.domain.engine.models.engine_id import EngineId


@dataclass(frozen=True, slots=True)
class RunHandle:
    run_id: UUID
    engine_id: EngineId
    run_dir: Path
    pid: int | None
