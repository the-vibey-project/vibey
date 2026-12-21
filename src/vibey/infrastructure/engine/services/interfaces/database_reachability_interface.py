# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seam of `infrastructure/db/reachability.py` (ADR-0016). Interfaces declare; they never
consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class DatabaseReachabilityInterface(Protocol):
    """Whether a database accepts a connection, said without ever echoing the DSN."""

    def check(self, dsn: str, *, timeout: float) -> str | None:
        """None when a connection opened and closed; otherwise why it did not, as the
        exception's type and message. The DSN is never part of the reason."""
        ...
