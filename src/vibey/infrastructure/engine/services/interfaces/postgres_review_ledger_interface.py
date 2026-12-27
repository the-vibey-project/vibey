# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.phase_ledger_interface import PhaseLedgerInterface


@runtime_checkable
class PostgresReviewLedgerInterface(PhaseLedgerInterface, Protocol):
    """The phase-ledger adapter used by review and deployment stages."""
