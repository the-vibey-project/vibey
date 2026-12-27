# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.outcome_table_interface import (
        OutcomeTableInterface,
    )


@runtime_checkable
class ReviewOutcomeReaderInterface(Protocol):
    """Reads the records the review workflow left behind. Never writes anything."""

    def tabulate(self, limit: int) -> OutcomeTableInterface:
        """The records of the last `limit` runs of the review workflow, newest first."""
        ...
