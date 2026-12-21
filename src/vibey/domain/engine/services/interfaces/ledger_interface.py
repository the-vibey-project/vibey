# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Ledger` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.event_kind import EventKind
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.services.interfaces.event_kind_parser_interface import (
        EventKindParserInterface,
    )


@runtime_checkable
class LedgerInterface(Protocol):
    @classmethod
    def event_kind_parser(cls) -> EventKindParserInterface: ...

    @staticmethod
    def canonical_bytes(payload: Mapping[str, object]) -> bytes: ...

    @staticmethod
    def digest_event(payload: Mapping[str, object]) -> str: ...

    @staticmethod
    def digest_range(events: Sequence[LedgerEvent]) -> str:
        """Order-sensitive Merkle-ish fold. Rule R6 depends on this."""
        ...

    @staticmethod
    def open_items(events: Sequence[LedgerEvent], kind: EventKind) -> tuple[str, ...]:
        """Ids opened by `kind` and not yet closed or superseded. The gate's primitive."""
        ...
