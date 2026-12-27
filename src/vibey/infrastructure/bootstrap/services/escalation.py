# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import time
from collections import deque

from vibey.infrastructure.bootstrap.services.interfaces.escalation_interface import (
    EscalationInterface,
)


class Escalation(EscalationInterface):
    """Sliding-window error history for the ERROR→CRITICAL escalation ladder."""

    @staticmethod
    def should_escalate(
        history: deque[float],
        *,
        threshold: int,
        window_seconds: float,
    ) -> bool:
        """Return True when the deque holds ``>= threshold`` events inside the
        sliding ``window_seconds``. Prunes stale entries in-place.
        """
        if threshold <= 0:
            return False
        now = time.monotonic()
        cutoff = now - window_seconds
        while history and history[0] < cutoff:
            history.popleft()
        history.append(now)
        return len(history) >= threshold
