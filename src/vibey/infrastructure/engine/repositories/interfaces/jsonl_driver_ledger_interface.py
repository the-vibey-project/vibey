# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `JsonlDriverLedger` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.failover_kind import FailoverKind
    from vibey.domain.engine.models.failover_record import FailoverRecord


@runtime_checkable
class JsonlDriverLedgerInterface(Protocol):
    def records(self) -> tuple[FailoverRecord, ...]: ...

    def append(
        self, kind: FailoverKind, *, at: datetime, payload: Mapping[str, object]
    ) -> None: ...

    def verify_chain(self) -> bool:
        """Every line names the digest of the line before it, from the genesis."""
        ...
