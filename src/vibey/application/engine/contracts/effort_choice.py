# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId


@dataclass(frozen=True, slots=True)
class EffortChoice:
    """One engine as a candidate for one effort, in a loop's by-effort view."""

    engine_id: EngineId
    model: str | None
    achieved: Effort
