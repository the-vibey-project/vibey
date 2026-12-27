# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts for keeping the ledger append-only by the database.

Mirrors `vibey/infrastructure/db/ledger_guard.py` (ADR-0016, ADR-0055). Interfaces
declare; they never consume.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class RoleIdentifierInterface(Protocol):
    """Quotes a role or relation name for DDL."""

    @staticmethod
    def quote(name: str) -> str:
        """`name` as a quoted identifier; raises ValueError on an unusable one."""
        ...
