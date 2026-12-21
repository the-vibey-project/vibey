# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seams behind `vibey state`: the database, the branch, the key, and the service that
syncs them (ADR-0086). Interfaces declare; they never consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    pass


@runtime_checkable
class StateStoreInterface(Protocol):
    """The local database, read whole and changed row by row."""

    async def snapshot(self) -> Any:
        """Every synced row, read in one consistent view."""
        ...

    async def apply(self, diff: Any) -> None:
        """Make every change in one transaction, each only if its row is still what the diff
        says it was before; raises `StateMoved`, changing nothing, when one is not."""
        ...

    async def base(self, remote: str) -> str | None:
        """The commit of `remote` this database last agreed with, or None."""
        ...

    async def set_base(self, remote: str, commit: str | None) -> None:
        """Record the commit this database now agrees with; None forgets it."""
        ...

    async def is_empty(self) -> bool:
        """Whether no synced table holds a row."""
        ...
