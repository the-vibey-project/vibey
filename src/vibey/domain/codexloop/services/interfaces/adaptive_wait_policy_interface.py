# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AdaptiveWaitPolicy` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class AdaptiveWaitPolicyInterface(Protocol):
    def next_probe_at(
        self, state: Any, now: datetime, attempt: int, deadline: datetime
    ) -> datetime: ...
