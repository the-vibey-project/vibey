# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from vibey.domain.engine.models.engine_id import EngineId

if TYPE_CHECKING:
    pass


@dataclass(frozen=True, slots=True)
class SlotOccupancy:
    engine_id: EngineId
    in_flight: int
    slots: int
