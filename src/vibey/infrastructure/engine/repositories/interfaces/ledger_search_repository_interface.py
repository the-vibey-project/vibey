# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LedgerSearchRepository` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.repositories.interfaces.ledger_search_compiler_interface import (
        LedgerSearchCompilerInterface,
    )


@runtime_checkable
class LedgerSearchRepositoryInterface(Protocol):
    @classmethod
    def ledger_search_sql(cls) -> LedgerSearchCompilerInterface: ...
