# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.application.engine.contracts.effort_ladder import EffortLadder
from vibey.application.engine.contracts.loop_view import LoopView
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.loop import Loop


@dataclass(frozen=True, slots=True)
class LoopsReport:
    """Everything `vibey loops` says: the efforts, the default loop and paid engine, the
    ladder, and both loops."""

    efforts: tuple[Effort, ...]
    default_loop: Loop
    paid_default_engine: EngineId
    ladder: EffortLadder
    loops: tuple[LoopView, ...]
