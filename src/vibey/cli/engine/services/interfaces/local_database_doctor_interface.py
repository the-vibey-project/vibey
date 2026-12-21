# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class LocalDatabaseDoctorInterface(Protocol):
    """`vibey doctor`'s two database sections (ADR-0055, sub-doctrine 10.j)."""

    async def security_lines(self) -> tuple[list[str], bool]:
        """The ledger guard and password-less access lines, and False when either failed."""
        ...

    async def security(self) -> bool:
        """Print `security_lines` and return its verdict."""
        ...

    async def passwordless_lines(self) -> tuple[list[str], bool]:
        """The `db-passwordless` line, and False on its FAIL."""
        ...

    async def passwordless(self) -> bool:
        """Print `passwordless_lines` and return its verdict."""
        ...
