# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class ShardHolding(StrEnum):
    """How much of the ledger a shard covers."""

    FULL = "full"
    """From the ledger's first event to its head when the shard was exported."""
    WINDOW = "window"
    """A stretch that does not start at the ledger's first event."""
