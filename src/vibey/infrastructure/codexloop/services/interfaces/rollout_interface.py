# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Rollout` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.codexloop.models.plan_windows import PlanWindows


@runtime_checkable
class RolloutInterface(Protocol):
    @staticmethod
    def read_rollout_rate_limits(
        *, codex_home: Path | None = ..., max_age: timedelta = ..., now: datetime | None = ...
    ) -> PlanWindows | None:
        """Return the newest contained rollout snapshot, or ``None``. Never raises."""
        ...
