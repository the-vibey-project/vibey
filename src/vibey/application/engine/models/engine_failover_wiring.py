# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.application.engine.services.interfaces.engine_failover_coordinator_interface import (
    EngineFailoverCoordinatorInterface,
)
from vibey.application.engine.services.interfaces.engine_failover_guard_interface import (
    EngineFailoverGuardInterface,
)
from vibey.application.engine.services.interfaces.engine_failover_prober_interface import (
    EngineFailoverProberInterface,
)


@dataclass(frozen=True, slots=True)
class EngineFailoverWiring:
    """What the composition root hands a worker: all None is failover switched off."""

    guard: EngineFailoverGuardInterface | None
    prober: EngineFailoverProberInterface | None
    coordinator: EngineFailoverCoordinatorInterface | None
