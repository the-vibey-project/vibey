# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresOrm` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from contextlib import AbstractAsyncContextManager
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class PostgresOrmInterface(Protocol):
    """The one way vibey reaches PostgreSQL, without owning schema migration."""

    @property
    def engine(self) -> Any:
        """The SQLAlchemy engine everything here draws its connections from."""
        ...

    def connect(self) -> AbstractAsyncContextManager[Any]:
        """A connection with no transaction open; what is not committed is rolled back."""
        ...

    def transaction(self) -> AbstractAsyncContextManager[Any]:
        """A transaction: committed on a clean exit, rolled back when the body raises."""
        ...

    def autocommit(self) -> AbstractAsyncContextManager[Any]:
        """A connection on which every statement commits on its own."""
        ...

    def session(self) -> AbstractAsyncContextManager[Any]:
        """Open one session; callers own transaction boundaries and commits."""
        ...

    async def dispose(self) -> None:
        """Release the engine's connections."""
        ...
