# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.capabilities.runners.models.lock_entry import LockEntry


@runtime_checkable
class LoopMarketplacesInterface(Protocol):
    """The part of the person's marketplace store a run's snapshot is resolved from."""

    @property
    def snapshots(self) -> Path:
        """Where each run's folder is made: `<store>/snapshots/run-*/`."""
        ...

    def locked(self) -> tuple[LockEntry, ...]:
        """What the lock file holds (none when there is no lock yet). Raises `LockError` for a
        lock that cannot be read whole."""
        ...

    def roots(self, lock: Sequence[LockEntry], declared: Iterable[str] = ...) -> dict[str, Path]:
        """The folder each marketplace is read from, for the resolver."""
        ...
