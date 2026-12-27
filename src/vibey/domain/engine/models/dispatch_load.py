# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from vibey.domain.engine.models.engine_id import EngineId

if TYPE_CHECKING:
    pass


@dataclass(frozen=True, slots=True)
class DispatchLoad:
    """What the queue and the ledger say right now, counted outside the domain.

    `in_flight` counts the unexpired leased jobs assigned to each engine, the job being
    selected excluded. `waited_seconds` is how long this job, on this attempt, has been
    held for a local slot (0.0 when it never was). `paid_overflow_today` is the number of
    `EngineOverflowSelected` events the project's ledger holds for the current UTC day.
    """

    in_flight: Mapping[EngineId, int] = field(default_factory=dict)
    waited_seconds: float = 0.0
    paid_overflow_today: int = 0
