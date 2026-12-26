# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.snapshot_store_interface import (
    SnapshotStoreInterface,
)


@runtime_checkable
class LedgerSnapshotStoreInterface(SnapshotStoreInterface, Protocol):
    """A forge snapshot store whose records live in the vibey ledger."""
