# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.selection import Selection

if TYPE_CHECKING:
    pass
from vibey.domain.engine.services.overflow_grounds import OverflowGrounds


@dataclass(frozen=True, slots=True)
class DispatchedSelection:
    """What a dispatched selection chose, and -- when it was paid overflow -- why."""

    engine_id: EngineId
    selection: Selection
    overflow: OverflowGrounds | None = None
