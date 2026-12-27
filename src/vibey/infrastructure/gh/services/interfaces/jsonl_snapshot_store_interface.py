# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.snapshot_store_interface import (
    SnapshotStoreInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.chain_interface import ChainInterface


@runtime_checkable
class JsonlSnapshotStoreInterface(SnapshotStoreInterface, Protocol):
    def path(self, forge_class: str) -> Path: ...

    def _load(self, forge_class: str) -> ChainInterface: ...
