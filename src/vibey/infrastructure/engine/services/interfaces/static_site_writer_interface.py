# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.ledger_site_writer_interface import (
    LedgerSiteWriterInterface,
)


@runtime_checkable
class StaticSiteWriterInterface(LedgerSiteWriterInterface, Protocol):
    """Writes the planned static ledger site."""
