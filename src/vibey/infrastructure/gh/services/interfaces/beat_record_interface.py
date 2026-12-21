# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seam for the sovereign heartbeat's timer, stood up from the tree (vibey ADR-0016).

Nothing here loads or unloads a unit unless it is asked to in so many words (`load=True`,
`apply=True`); every other call reads or writes files only.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class BeatRecordInterface(Protocol):
    """What one `sovereign --beat` did, as `heartbeat status` reads it back."""

    at: float

    published: bool

    resting_until: float | None

    reason: str

    def write(self, path: Path) -> None:
        """Atomically, so a status read never sees half a record."""
        ...
