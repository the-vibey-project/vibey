# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass

from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.phase import Phase


@dataclass(frozen=True, slots=True)
class EffortLadder:
    """Where each phase starts and how BUILD climbs (domain/effort.py)."""

    phase_base: Mapping[Phase, Effort]
    build_attempts: tuple[Effort, ...]
    exhausted_after: int
    rotates_when_effort_rises: bool
