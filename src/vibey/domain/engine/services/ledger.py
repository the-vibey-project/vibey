# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Final

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.unrecognized_provenance import UnrecognizedProvenance
from vibey.domain.engine.services.interfaces.ledger_interface import LedgerInterface
from vibey.domain.engine.services.interfaces.stored_value_parser_interface import (
    StoredValueParserInterface,
)
from vibey.domain.engine.services.stored_value_parser import StoredValueParser

if TYPE_CHECKING:
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.models.unrecognized_event_kind import UnrecognizedEventKind
    from vibey.domain.engine.services.event_kind_parser import EventKindParser

type LedgerEventKind = EventKind | UnrecognizedEventKind
type StoredProvenance = Provenance | UnrecognizedProvenance


class Ledger(LedgerInterface):
    """The append-only, vendor-neutral event ledger (ADR-0003). This module is
    pure projection logic over an in-memory event sequence -- persistence lives
    in infrastructure/.

    **Readers are forward compatible; writers are strict (vibey#275).** The ledger is
    shared by every vibey in the fleet, and during a rolling upgrade or after a
    rollback some of them are older than the rows they read. A kind this version has
    no `EventKind` member for is read as an `UnrecognizedEventKind` carrying the
    stored text: kept, never dropped and never raised, so it still reaches every full
    ledger handed on and every digest folded over the range. Every projection here
    matches kinds by identity against `EventKind` members, so an unrecognized kind
    matches none of them and is skipped. Writing stays strict: a draft carries an
    `EventKind`, so vibey can only ever append a kind it knows.

    The same holds for the event's other closed vocabularies (vibey#287): `phase`,
    `engine_id` and `provenance` are read through `vibey/domain/stored_value.py`, so a
    phase, an engine or a trust class a newer vibey wrote is kept as its stored text.
    """

    _KNOWN_KIND_VALUES: Final = frozenset(kind.value for kind in EventKind)

    """What a stored event's kind reads as: a member this vibey knows, or the text of
one it does not. Narrow with `isinstance(kind, EventKind)` before using anything
only a member has (its `name`, `CLOSABLE`, a `Mapping[EventKind, ...]` key)."""

    @classmethod
    @functools.cache
    def event_kind_parser(cls) -> EventKindParser:
        from vibey.domain.engine.services.event_kind_parser import EventKindParser

        return EventKindParser()

    """The parser every ledger reader shares. Stateless, so one instance serves."""

    CLOSABLE: frozenset[EventKind] = frozenset(
        {
            EventKind.QUESTION_ASKED,
            EventKind.DECISION_RECORDED,
            EventKind.ASSUMPTION_STATED,
            EventKind.FINDING_RAISED,
        }
    )

    CLOSES: Mapping[EventKind, EventKind] = {
        EventKind.ANSWER_GIVEN: EventKind.QUESTION_ASKED,
        EventKind.FINDING_RESOLVED: EventKind.FINDING_RAISED,
    }

    _ID_FIELD: Mapping[EventKind, str] = {
        EventKind.QUESTION_ASKED: "question_id",
        EventKind.ANSWER_GIVEN: "question_id",
        EventKind.DECISION_RECORDED: "decision_id",
        EventKind.ASSUMPTION_STATED: "assumption_id",
        EventKind.FINDING_RAISED: "finding_id",
        EventKind.FINDING_RESOLVED: "finding_id",
    }

    """What a stored provenance reads as: a member, or the text of one this vibey does
not know. Narrow with `isinstance(provenance, Provenance)` before writing it."""

    PROVENANCE_PARSER: Final[StoredValueParserInterface[Provenance, UnrecognizedProvenance]] = (
        StoredValueParser(Provenance, UnrecognizedProvenance)
    )

    """The parser every reader of a `provenance` column shares. Stateless."""

    @staticmethod
    def canonical_bytes(payload: Mapping[str, object]) -> bytes:
        return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode()

    @staticmethod
    def digest_event(payload: Mapping[str, object]) -> str:
        return hashlib.sha256(Ledger.canonical_bytes(payload)).hexdigest()

    @staticmethod
    def digest_range(events: Sequence[LedgerEvent]) -> str:
        """Order-sensitive Merkle-ish fold. Rule R6 depends on this."""
        h = hashlib.sha256()
        for e in sorted(events, key=lambda x: x.seq):
            h.update(str(e.seq).encode())
            h.update(b"\x00")
            h.update(e.digest.encode())
        return h.hexdigest()

    @staticmethod
    def open_items(events: Sequence[LedgerEvent], kind: EventKind) -> tuple[str, ...]:
        """Ids opened by `kind` and not yet closed or superseded. The gate's
        primitive."""
        if kind not in Ledger.CLOSABLE:
            raise ValueError(f"{kind} is not a closable event kind")

        closing_kind = next((k for k, closes in Ledger.CLOSES.items() if closes is kind), None)
        id_field = Ledger._ID_FIELD[kind]

        opened: dict[str, int] = {}
        for e in sorted(events, key=lambda x: x.seq):
            if not e.interpretable:
                continue
            if e.kind is kind:
                item_id = str(e.payload[id_field])
                opened[item_id] = e.seq
                if kind is EventKind.DECISION_RECORDED:
                    superseded = e.payload.get("supersedes")
                    if superseded is not None:
                        opened.pop(str(superseded), None)
            elif closing_kind is not None and e.kind is closing_kind:
                item_id = str(e.payload[id_field])
                opened.pop(item_id, None)

        return tuple(sorted(opened, key=lambda item_id: opened[item_id]))
