# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contract behind moving everything that is not code out of `src/` (ADR-0119)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class RestructureRootInterface(Protocol):
    """Plans and applies the move of tenant docs, plugins, scripts and meta files to the root."""

    def file_moves(self) -> dict[str, str]:
        """Every tracked file with a destination, old path to new."""
        ...

    def deletions(self) -> list[str]:
        """Tracked files removed because a root file already says the same thing."""
        ...

    def leftovers(self) -> list[str]:
        """Tracked files outside `src/vibey` that no row of the table covers."""
        ...

    def plan(self) -> str:
        """A summary of what `apply` would do, changing nothing."""
        ...

    def apply(self) -> list[str]:
        """Move, delete, then rewrite the path references; return what needs a person."""
        ...
