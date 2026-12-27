# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass

from vibey.application.engine.contracts.effort_choice import EffortChoice
from vibey.application.engine.contracts.loop_engine import LoopEngine
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_tier import EngineTier
from vibey.domain.engine.models.loop import Loop


@dataclass(frozen=True, slots=True)
class LoopView:
    """One of the two loops (8.c) and every engine its tier holds. `by_effort` offers only
    the engines not repealed."""

    loop: Loop
    tier: EngineTier
    default: bool
    declared_only: bool
    engines: tuple[LoopEngine, ...]
    by_effort: Mapping[Effort, tuple[EffortChoice, ...]]
