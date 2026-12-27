# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.models.ledger_shard import LedgerShard
    from vibey.application.engine.models.ledger_site_plan import LedgerSitePlan


@runtime_checkable
class LedgerSiteBuilderInterface(Protocol):
    """Builds the static JSON surface from a shard. Needs no database."""

    def plan(self, shard: LedgerShard) -> LedgerSitePlan:
        """Check the shard and lay out every document. Raises `InvalidLedgerShard`."""
        ...

    def build(self, source: Path, out: Path) -> LedgerSitePlan:
        """Read the shard at `source`, plan it, and write the site into `out`."""
        ...
