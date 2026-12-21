# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING

from vibey.domain.engine.models.engine_id import EngineId

if TYPE_CHECKING:
    pass


@dataclass(frozen=True, slots=True)
class LocalSession:
    """One local engine's BUILD session as the ledger recorded it: its first and last
    event for one job on that engine."""

    engine_id: EngineId
    started_at: datetime
    ended_at: datetime
