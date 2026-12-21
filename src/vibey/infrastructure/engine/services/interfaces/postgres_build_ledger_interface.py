# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.build_ledger_interface import BuildLedgerInterface


@runtime_checkable
class PostgresBuildLedgerInterface(BuildLedgerInterface, Protocol):
    """The Postgres implementation of the BUILD ledger port."""
