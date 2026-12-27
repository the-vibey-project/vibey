# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.reorder_refused import ReorderRefused


class PriorityRefused(ReorderRefused):
    """A request to reorder the queue came from an account or source with no grant
    (12.j). `requested_by` is who asked, as the ledger records it."""

    def __init__(self, requested_by: str, reason: str) -> None:
        self.requested_by = requested_by
        self.reason = reason
        super().__init__(f"refused: {reason}")
