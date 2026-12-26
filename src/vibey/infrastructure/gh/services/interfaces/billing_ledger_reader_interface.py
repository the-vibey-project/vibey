# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.billing_ledger_snapshot import BillingLedgerSnapshot


@runtime_checkable
class BillingLedgerReaderInterface(Protocol):
    def read(self, path: Path, *, cycle: int | None = None) -> BillingLedgerSnapshot: ...
