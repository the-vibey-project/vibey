# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The declared contract for reading pinned versions out of a lockfile (#134; ADR-0016)."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class LockfileVersionsInterface(Protocol):
    """Reads which versions a lockfile resolved for each distribution."""

    def read(self, lock: Path) -> Mapping[str, frozenset[str]]:
        """Normalised distribution name to every version `lock` resolved for it.

        A distribution the lock names without a version is absent. Raises `OSError` when
        the file cannot be read and `ValueError` when it is not a lockfile.
        """
        ...

    def normalise(self, distribution: str) -> str:
        """`distribution` as the keys of `read` spell it."""
        ...
