# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LedgerCorpusRefreshRecord` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.corpus_refresh_record_interface import (
    CorpusRefreshRecordInterface,
)


@runtime_checkable
class LedgerCorpusRefreshRecordInterface(CorpusRefreshRecordInterface, Protocol):
    """The refresh record kept on the ledger."""
