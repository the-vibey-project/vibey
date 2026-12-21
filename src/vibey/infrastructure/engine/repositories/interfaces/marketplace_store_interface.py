# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `MarketplaceStore` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.capabilities.runners.models.lock_entry import LockEntry
    from vibey.capabilities.runners.models.marketplace_spec import MarketplaceSpec
    from vibey.infrastructure.engine.models.marketplace_update import MarketplaceUpdate


@runtime_checkable
class MarketplaceStoreInterface(Protocol):
    @property
    def lock_path(self) -> Path: ...

    @property
    def marketplaces(self) -> Path: ...

    @property
    def snapshots(self) -> Path: ...

    def shipped_root(self) -> Path: ...

    def locked(self) -> tuple[LockEntry, ...]: ...

    def update(self, spec: MarketplaceSpec) -> MarketplaceUpdate: ...

    def roots(
        self, lock: Sequence[LockEntry], declared: Iterable[str] = ...
    ) -> dict[str, Path]: ...
