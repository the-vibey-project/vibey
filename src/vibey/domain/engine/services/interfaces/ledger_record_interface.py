# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LedgerRecord` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.ledger_record_codec_interface import (
        LedgerRecordCodecInterface,
    )


@runtime_checkable
class LedgerRecordInterface(Protocol):
    @classmethod
    def ledger_records(cls) -> LedgerRecordCodecInterface: ...
