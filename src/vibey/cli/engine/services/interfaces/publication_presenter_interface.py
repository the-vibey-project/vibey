# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts behind `vibey ledger export` and `vibey ledger site`.

Mirrors `vibey/cli/ledger_publication.py` (ADR-0016). Interfaces declare; they never
consume. The types the seams are declared over are imported under TYPE_CHECKING only.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.models.ledger_shard import LedgerShard
    from vibey.application.engine.models.ledger_site_plan import LedgerSitePlan


@runtime_checkable
class PublicationPresenterInterface(Protocol):
    """Says, in lines a person reads, what was published and what was withheld."""

    def exported(self, shard: LedgerShard, out: Path) -> list[str]:
        """What the export wrote, every count of what it withheld, and the chain head."""
        ...

    def built(self, plan: LedgerSitePlan, out: Path) -> list[str]:
        """What the site build wrote, and every count of what the shard withheld."""
        ...
