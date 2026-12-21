# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The PostgreSQL connection seam.

Mirrors `vibey/infrastructure/db/connector.py` (ADR-0016). Interfaces declare;
they never consume.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class PostgresConnectorInterface(Protocol):
    """Opens one connection to a database, so a check that only needs to ask a few
    questions of a server can be given a server that answers them without a socket."""

    async def connect(self, dsn: str) -> Any:
        """A connection to `dsn`; raises `OSError` or `asyncpg.PostgresError` when it cannot."""
        ...
