# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from enum import StrEnum


class SyncState(StrEnum):
    """Where a sync left the two ends, or where a status found them."""

    IN_SYNC = "in-sync"
    SYNCED = "synced"
    PENDING = "pending"
    CONFLICT = "conflict"
