# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One stored settings table a refresh would replace."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ConfigTableChange:
    table: str
    keys: tuple[str, ...]
    """The keys that differ, sorted. Names only: values never reach the ledger."""
    value: object | None
    """What the table becomes; None removes it."""
