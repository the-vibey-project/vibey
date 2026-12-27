# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `FailoverStatus` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Protocol, runtime_checkable


@runtime_checkable
class FailoverStatusInterface(Protocol):
    def probe_due(self, now: datetime, *, interval: timedelta | None = ...) -> bool:
        """A probe may run: a failover is active and its scheduled time has come."""
        ...

    @property
    def may_hand_back(self) -> bool: ...
