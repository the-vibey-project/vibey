# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The ledger archive refused to write (vibey#114)."""

from vibey.domain.engine.models.vibey_error import VibeyError


class LedgerArchiveError(VibeyError):
    """An archived object is missing, unreadable back, or differs from what would be written.

    An exception type, so it has no interface beside it. An archived object is never
    replaced.
    """
