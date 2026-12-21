# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.ledger_search_interface import (
    LedgerSearchInterface,
)


@runtime_checkable
class PostgresLedgerSearchRepositoryInterface(LedgerSearchInterface, Protocol):
    """The Postgres implementation of the searchable-ledger port."""
