# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.vibey_error import VibeyError


class LeaseReapIncomplete(VibeyError):
    """Some expired leases could not be reaped (ADR-0056, #1108 review finding 8).

    Each lease is reaped in a transaction of its own, so one row that cannot be moved never
    rolls back or blocks the others. `reaped` holds the verdicts that were written and
    recorded; `failures` names each lease left as it was, and why. Raised only after every
    other lease was tried.
    """

    def __init__(self, reaped: tuple[object, ...], failures: tuple[str, ...]) -> None:
        self.reaped = reaped
        self.failures = failures
        super().__init__(
            f"{len(failures)} expired lease(s) could not be reaped, {len(reaped)} were: "
            + "; ".join(failures)
        )
