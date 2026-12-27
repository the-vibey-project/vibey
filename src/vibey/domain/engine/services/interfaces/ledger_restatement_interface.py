# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.event_kind import EventKind
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.models.ledger_identity import LedgerIdentity
    from vibey.domain.engine.models.phase import Phase


@runtime_checkable
class LedgerRestatementInterface(Protocol):
    """When an append would only say again what the ledger already says."""

    def identity(
        self,
        kind: EventKind,
        payload: Mapping[str, object],
        *,
        job_id: UUID | None,
        causation_id: UUID | None,
    ) -> LedgerIdentity | None:
        """What the entry is about, or ``None`` when it must always be appended."""
        ...

    def latest(self, events: Sequence[LedgerEvent], identity: LedgerIdentity) -> LedgerEvent | None:
        """The highest-``seq`` event of ``events`` that speaks about ``identity``."""
        ...

    def restates(
        self,
        latest: LedgerEvent | None,
        *,
        job_id: UUID | None,
        cycle: int,
        phase: Phase,
        kind: EventKind,
        digest: str,
    ) -> bool:
        """True when ``latest`` is this same job saying this same thing."""
        ...
