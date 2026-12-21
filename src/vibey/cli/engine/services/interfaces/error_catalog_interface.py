# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.cli.engine.models.error_entry import ErrorEntry


@runtime_checkable
class ErrorCatalogInterface(Protocol):
    """The declared table of vibey's error codes."""

    def entries(self) -> Sequence[ErrorEntry]:
        """Every entry, in the order the table declares them."""
        ...

    def entry_for(self, exc_type: type[BaseException]) -> ErrorEntry | None:
        """The entry for exactly this type (no inheritance fallback), or None."""
        ...

    def by_code(self, code: str) -> ErrorEntry | None:
        """The entry with this code, matched case-insensitively, or None."""
        ...
