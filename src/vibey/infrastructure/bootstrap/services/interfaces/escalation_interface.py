# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Escalation` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections import deque
from typing import Protocol, runtime_checkable


@runtime_checkable
class EscalationInterface(Protocol):
    @staticmethod
    def should_escalate(history: deque[float], *, threshold: int, window_seconds: float) -> bool:
        """Return True when the deque holds ``>= threshold`` events inside the sliding ``window_seconds``. Prunes stale entries in-place."""
        ...
