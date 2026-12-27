# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class CapHistoryEntry:
    """One recorded change to a cap, as the ledger holds it: `old` and `new` are the
    stored values, `None` for uncapped."""

    at: datetime
    by: str | None
    field: str
    old: object
    new: object
