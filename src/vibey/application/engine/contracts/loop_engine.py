# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.application.engine.contracts.effort_run import EffortRun
from vibey.domain.engine.services.engine_descriptor import EngineDescriptor


@dataclass(frozen=True, slots=True)
class LoopEngine:
    """One engine as `vibey loops` reports it: its descriptor, how it stands right now,
    every effort it can be asked for, and the argv template of its `run`. A `repealed`
    engine (canon 8.b) stays listed and is never offered for selection."""

    descriptor: EngineDescriptor
    enabled: bool
    switch: str | None
    default_model: str | None
    efforts: tuple[EffortRun, ...]
    run: tuple[str, ...]
    repealed: bool = False
    notes: tuple[str, ...] = ()
    on_by_default: bool = False
