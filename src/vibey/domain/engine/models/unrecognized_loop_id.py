# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from typing import ClassVar

from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.unrecognized_value import UnrecognizedValue


@dataclass(frozen=True, slots=True)
class UnrecognizedLoopId(UnrecognizedValue):
    """A stored loop id this vibey has no `Loop` member for (vibey#287).

    A newer vibey that grew a third loop writes it into ledger events and run messages that
    reach the older workers of a rolling upgrade at once. An older worker never routes to
    such a loop; what it must not do is crash on the row.
    """

    members: ClassVar[frozenset[str]] = frozenset(loop.value for loop in Loop)
