# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class FitJournalInterface(Protocol):
    """The fit journal: one writer and one reader of its lines."""

    @property
    def path(self) -> Path | None:
        """Where the journal lives, or `None` for one that keeps nothing."""
        ...

    def append(self, entry: Mapping[str, object]) -> None:
        """Append one entry as one line; never raises, never rewrites."""
        ...

    def entries(self, kind: str, *, last: int | None = None) -> list[dict[str, Any]]:
        """Every entry of `kind`, oldest first, or only the `last` of them; a damaged
        journal yields what it can."""
        ...
