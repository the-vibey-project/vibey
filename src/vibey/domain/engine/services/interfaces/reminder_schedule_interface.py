# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts behind gate notices.

Mirrors `vibey/domain/gate_notice.py` (ADR-0016). Interfaces declare; they never consume.
The domain types the seams are declared over are imported under TYPE_CHECKING only.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ReminderScheduleInterface(Protocol):
    """When a waiting gate is reminded about."""

    after_seconds: int

    every_seconds: int

    max_reminders: int

    def due(self, *, waited_seconds: float, recorded: frozenset[int], silent: bool) -> int | None:
        """The notice number to send now -- 0 when the raise notice is not on record --
        or None when nothing is due."""
        ...
