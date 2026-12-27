# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contract behind moving the tenants' tests into the root tests tree (ADR-0116)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class RestructureTestsInterface(Protocol):
    """Plans and applies the move of every tenant's tests to `tests/<layer>/<context>/`."""

    def file_moves(self) -> dict[str, str]:
        """Every tracked file under a tenant tests root, old path to new."""
        ...

    def plan(self) -> str:
        """A summary of what `apply` would do, changing nothing."""
        ...

    def apply(self) -> list[str]:
        """Move the files, write the empty `__init__.py` files and the conftest shims."""
        ...
