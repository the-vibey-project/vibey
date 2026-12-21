# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LocalMarketplaceCopier` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.marketplace_source_interface import (
        MarketplaceSourceInterface,
    )
    from vibey.infrastructure.engine.models.fetch_result import FetchResult


@runtime_checkable
class LocalMarketplaceCopierInterface(Protocol):
    def fetch(
        self, source: MarketplaceSourceInterface, ref: str | None, into: Path
    ) -> FetchResult: ...
