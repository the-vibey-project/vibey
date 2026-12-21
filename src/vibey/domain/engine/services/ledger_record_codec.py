# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable, Mapping
from datetime import datetime
from uuid import UUID

from vibey.domain.engine.models.invalid_ledger_record import InvalidLedgerRecord
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.services.engine import Engine
from vibey.domain.engine.services.interfaces.ledger_record_codec_interface import (
    LedgerRecordCodecInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.phase_support import PhaseSupport


class LedgerRecordCodec(LedgerRecordCodecInterface):
    """Writes and reads the per-event JSON object. Stateless."""

    @property
    def field_names(self) -> frozenset[str]:
        from vibey.domain.engine.services.ledger_record import LedgerRecord

        return LedgerRecord.RECORD_FIELDS

    def to_fields(self, event: LedgerEvent) -> dict[str, object]:
        return {
            "event_id": str(event.event_id),
            "project_id": str(event.project_id),
            "cycle": event.cycle,
            "phase": event.phase.value,
            "seq": event.seq,
            "kind": event.kind.value,
            "engine_id": event.engine_id.value if event.engine_id is not None else None,
            "job_id": str(event.job_id) if event.job_id is not None else None,
            "causation_id": str(event.causation_id) if event.causation_id is not None else None,
            "correlation_id": str(event.correlation_id),
            "provenance": event.provenance.value,
            "produced_at": event.produced_at.isoformat(),
            "payload": event.payload,
            "digest": event.digest,
        }

    def from_fields(self, fields: Mapping[str, object]) -> LedgerEvent:
        from vibey.domain.engine.services.ledger_record import LedgerRecord

        missing = LedgerRecord.RECORD_FIELDS - fields.keys()
        if missing:
            raise InvalidLedgerRecord(f"missing field(s): {', '.join(sorted(missing))}")
        extra = fields.keys() - LedgerRecord.RECORD_FIELDS
        if extra:
            raise InvalidLedgerRecord(f"unknown field(s): {', '.join(sorted(extra))}")
        payload = fields["payload"]
        if not isinstance(payload, Mapping):
            raise InvalidLedgerRecord("'payload' must be a JSON object")
        return LedgerEvent(
            event_id=self._uuid(fields, "event_id"),
            project_id=self._uuid(fields, "project_id"),
            cycle=self._integer(fields, "cycle"),
            phase=self._stored(fields, "phase", PhaseSupport.PHASE_PARSER.parse),
            seq=self._integer(fields, "seq"),
            kind=self._stored(fields, "kind", Ledger.event_kind_parser().parse),
            engine_id=self._optional(
                fields,
                "engine_id",
                lambda key: self._stored(fields, key, Engine.engine_id_parser().parse),
            ),
            job_id=self._optional(fields, "job_id", lambda key: self._uuid(fields, key)),
            causation_id=self._optional(
                fields, "causation_id", lambda key: self._uuid(fields, key)
            ),
            correlation_id=self._uuid(fields, "correlation_id"),
            provenance=self._stored(fields, "provenance", Ledger.PROVENANCE_PARSER.parse),
            produced_at=self._instant(fields, "produced_at"),
            payload=dict(payload),
            digest=self._text(fields, "digest"),
        )

    @staticmethod
    def _text(fields: Mapping[str, object], key: str) -> str:
        value = fields[key]
        if not isinstance(value, str):
            raise InvalidLedgerRecord(f"{key!r} must be a string, not {type(value).__name__}")
        return value

    @staticmethod
    def _integer(fields: Mapping[str, object], key: str) -> int:
        value = fields[key]
        # bool is an int subclass; `true` is not a sequence number.
        if isinstance(value, bool) or not isinstance(value, int):
            raise InvalidLedgerRecord(f"{key!r} must be an integer, not {type(value).__name__}")
        return value

    def _uuid(self, fields: Mapping[str, object], key: str) -> UUID:
        text = self._text(fields, key)
        try:
            return UUID(text)
        except ValueError as exc:
            raise InvalidLedgerRecord(f"{key!r} is not a UUID: {text!r}") from exc

    def _stored[T](self, fields: Mapping[str, object], key: str, parse: Callable[[str], T]) -> T:
        """A closed vocabulary's value, kept whole when this vibey has no member for it.

        A later release retires members (ADR-0078 retired `agyloop`), and the ledger it
        left behind is real: refusing it would make the oldest history the one thing the
        explorer cannot show. The value must still be text; a number is refused.
        """
        return parse(self._text(fields, key))

    @staticmethod
    def _optional[T](fields: Mapping[str, object], key: str, read: Callable[[str], T]) -> T | None:
        return None if fields[key] is None else read(key)

    def _instant(self, fields: Mapping[str, object], key: str) -> datetime:
        text = self._text(fields, key)
        try:
            moment = datetime.fromisoformat(text)
        except ValueError as exc:
            raise InvalidLedgerRecord(f"{key!r} is not an ISO-8601 time: {text!r}") from exc
        if moment.utcoffset() is None:
            raise InvalidLedgerRecord(f"{key!r} has no zone: {text!r}")
        return moment
