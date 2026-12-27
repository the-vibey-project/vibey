# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.candidate import Candidate
from vibey.domain.engine.models.engine_id import EngineId


@dataclass(frozen=True, slots=True)
class Selection:
    engine_id: EngineId
    candidates: tuple[Candidate, ...]  # updated SWRR state
