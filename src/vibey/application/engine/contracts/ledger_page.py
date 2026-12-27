# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class LedgerPage:
    """Ledger events after a `seq`, oldest first; `last_seq` is None when the page is empty."""

    events: tuple[Mapping[str, Any], ...]
    last_seq: int | None
