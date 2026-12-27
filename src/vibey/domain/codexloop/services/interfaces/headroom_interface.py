# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Headroom` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Protocol, runtime_checkable


@runtime_checkable
class HeadroomInterface(Protocol):
    @property
    def known(self) -> bool: ...

    def staled(self, *, now: datetime, max_staleness: timedelta) -> HeadroomInterface:
        """F2: past its shelf life a reading becomes unknown, not stale."""
        ...
