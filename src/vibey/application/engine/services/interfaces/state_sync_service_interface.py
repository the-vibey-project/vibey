# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    pass


@runtime_checkable
class StateSyncServiceInterface(Protocol):
    """Keeps a database and its branch the same."""

    async def status(self) -> Any:
        """What a sync would pull and push, writing nothing at either end."""
        ...

    async def sync(self, *, push: bool = ...) -> Any:
        """Merge both ends and write the result to each; with `push=False`, only here."""
        ...

    async def export(self) -> bytes:
        """This database's rows, sealed, with the commit it last agreed with."""
        ...

    async def restore(self, sealed: bytes) -> Any:
        """Load an export into this database, which must hold no synced row."""
        ...

    async def forget(self) -> None:
        """Forget the commit this database last agreed with: the next sync is a first one."""
        ...
