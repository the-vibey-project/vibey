# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.models.ledger_site_plan import LedgerSitePlan


@runtime_checkable
class LedgerSiteWriterInterface(Protocol):
    """Writes a planned static site to a directory."""

    def write(self, plan: LedgerSitePlan, directory: Path) -> None:
        """Write every planned document under `directory`, and remove stale ones
        from the subdirectories the plan owns."""
        ...
