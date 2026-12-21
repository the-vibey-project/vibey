# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from datetime import datetime

from vibey.domain.codexloop.services.interfaces.waiting_support_interface import (
    WaitingSupportInterface,
)


class WaitingSupport(WaitingSupportInterface):
    """Adaptive wait policy: the next instant to probe, never a blind sleep."""

    @staticmethod
    def _clamp(instant: datetime, now: datetime, deadline: datetime) -> datetime:
        return min(deadline, max(now, instant))
