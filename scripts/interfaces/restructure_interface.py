# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contract behind the one-tree restructure (ADR-0115)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class RestructureInterface(Protocol):
    """Plans and applies the move of the eight packages into `src/vibey/<layer>/<context>`."""

    def module_map(self) -> dict[str, str]:
        """Every old dotted module (and package) to its new dotted name."""
        ...

    def file_moves(self) -> dict[str, str]:
        """Every tracked file under a package root, old repository path to new."""
        ...

    def plan(self) -> str:
        """A summary of what `apply` would do, changing nothing."""
        ...

    def apply(self) -> list[str]:
        """Move the files, then rewrite the old names; returns what could not be rewritten."""
        ...
