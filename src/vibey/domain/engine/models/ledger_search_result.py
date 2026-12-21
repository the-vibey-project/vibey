# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.ledger_event import LedgerEvent


@dataclass(frozen=True, slots=True)
class LedgerSearchResult:
    """The events a search matched, oldest first, and whether older matches
    were left out because the limit was reached."""

    events: tuple[LedgerEvent, ...]
    truncated: bool
