# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LedgerWindowPlan` offers; interfaces declare, they never consume."""

from typing import Protocol, runtime_checkable


@runtime_checkable
class LedgerWindowPlanInterface(Protocol):
    def due(self, latest_seq: int, *, standard_n: int) -> tuple[tuple[int, int], ...]:
        """Every whole window `(first_seq, last_seq)` older than the newest `standard_n`."""
        ...
