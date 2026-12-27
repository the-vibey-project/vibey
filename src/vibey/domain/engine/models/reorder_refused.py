# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.vibey_error import VibeyError


class ReorderRefused(VibeyError):
    """A request to reorder the queue was refused, and nothing moved (ADR-0054).

    Every subclass is a reason a bump or an un-bump did not happen. The service
    records each one on the ledger as `JobPriorityRefused` before it reaches the
    caller: every request is recorded, whatever became of it (contract item 5).
    """
