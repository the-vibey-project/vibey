# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from vibey.domain.engine.services.interfaces.utc_day_interface import UtcDayInterface

if TYPE_CHECKING:
    pass


class UtcDay(UtcDayInterface):
    """The UTC day an instant falls in. The cap is per UTC day (ADR-0079)."""

    def start(self, at: datetime) -> datetime:
        """Midnight UTC at the start of `at`'s day. A naive `at` is refused: a day
        boundary of an instant whose zone nobody knows is a guess."""
        if at.tzinfo is None:
            raise ValueError("a UTC day needs an aware instant")
        utc = at.astimezone(UTC)
        return utc.replace(hour=0, minute=0, second=0, microsecond=0)

    def label(self, at: datetime) -> str:
        return self.start(at).date().isoformat()
