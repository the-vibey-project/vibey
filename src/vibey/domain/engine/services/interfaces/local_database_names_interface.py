# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for a local vibey database's names and libpq's password-file format.

Mirrors `vibey/domain/local_database.py` (ADR-0016). Interfaces declare; they never consume.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class LocalDatabaseNamesInterface(Protocol):
    database: str
    owner_role: str
    app_role: str
    host: str
    port: int

    @property
    def roles(self) -> tuple[str, str]:
        """The owner, then the application role."""
        ...

    def dsn(self, role: str) -> str:
        """The password-free DSN `role` connects with."""
        ...

    @property
    def owner_dsn(self) -> str:
        """The owner's DSN, for `vibey migrate` alone."""
        ...

    @property
    def app_dsn(self) -> str:
        """The application role's DSN (`VIBEY_PG_URL`)."""
        ...
