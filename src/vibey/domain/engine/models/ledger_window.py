# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A run of ledger seqs that one segment seals (vibey#114)."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LedgerWindow:
    first_seq: int
    last_seq: int

    @property
    def subject(self) -> str:
        """The window's name in a job's idempotency key."""
        return f"{self.first_seq}-{self.last_seq}"
