# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId


@dataclass(frozen=True, slots=True)
class FailoverRestriction:
    """What an active engine failover requires of selection (ADR-0070): the engine the
    project's jobs run on, at the effort the failover names."""

    target: EngineId
    effort: Effort
