# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import TYPE_CHECKING

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.services.interfaces.event_kind_parser_interface import (
    EventKindParserInterface,
)

if TYPE_CHECKING:
    from vibey.domain.engine.models.unrecognized_event_kind import UnrecognizedEventKind

type LedgerEventKind = EventKind | UnrecognizedEventKind


class EventKindParser(EventKindParserInterface):
    """Reads a stored kind. Never raises: a value this vibey knows is its
    `EventKind` member, and anything else is an `UnrecognizedEventKind` carrying
    the exact text. Matching is exact -- `event.kind` holds a member's value
    verbatim, so a case variant is not that member, it is another kind."""

    def parse(self, raw: str) -> LedgerEventKind:
        from vibey.domain.engine.models.unrecognized_event_kind import UnrecognizedEventKind
        from vibey.domain.engine.services.ledger import Ledger

        if raw in Ledger._KNOWN_KIND_VALUES:
            return EventKind(raw)
        return UnrecognizedEventKind(raw)
