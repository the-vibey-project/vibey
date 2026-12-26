# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from collections.abc import Sequence
from uuid import UUID

from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.tier_config import TierConfig
from vibey.domain.engine.services.interfaces.ledger_record_codec_interface import (
    LedgerRecordCodecInterface,
)
from vibey.domain.engine.services.interfaces.ledger_tier_manager_interface import (
    LedgerTierManagerInterface,
)
from vibey.domain.engine.services.ledger_record import LedgerRecord
from vibey.infrastructure.engine.models.tier_record_error import TierRecordError
from vibey.infrastructure.engine.services.interfaces.compression_codec_interface import (
    CompressionCodecInterface,
)
from vibey.infrastructure.engine.services.interfaces.ledger_tier_store_interface import (
    LedgerTierStoreInterface,
)
from vibey.infrastructure.engine.services.interfaces.tier_manager_interface import (
    TierManagerInterface,
)
from vibey.infrastructure.engine.services.zlib_codec import ZlibCodec


class TierManager(TierManagerInterface, LedgerTierManagerInterface):
    """Move and read ledger events across an injected raw/compressed store."""

    def __init__(
        self,
        store: LedgerTierStoreInterface,
        codec: CompressionCodecInterface = ZlibCodec.default_codec(),
        records: LedgerRecordCodecInterface = LedgerRecord.ledger_records(),
    ) -> None:
        self._store = store
        self._codec = codec
        self._records = records

    def reconcile_tiers(self, project_id: UUID, config: TierConfig) -> tuple[int, int]:
        """Compress all but the newest ``standard_n`` events, then verify each copy.

        The current store port exposes one lossless compressed tier. ``mid_tier_n`` and
        ``archive_tier``/``archival_node`` remain policy inputs for a future physical archival store;
        no record is discarded merely because that store is not configured.
        """
        raw = sorted(self._store.raw_events(project_id), key=lambda event: event.seq)
        # vibey#114: the newest record always stays raw (N > 0), even for a config
        # object that says less, so a reconcile never empties the hot tier.
        keep_raw = max(config.standard_n, 1)
        candidates = raw[:-keep_raw]
        for event in candidates:
            record = self._encode(event)
            existing = self._store.compressed_record(project_id, event.seq)
            if existing is None:
                self._store.put_compressed(project_id, event.seq, self._codec.compress(record))
            # Read the compressed tier itself: `get_event` would answer from the raw copy
            # that is still here, and so never decode the bytes about to replace it.
            stored = self._store.compressed_record(project_id, event.seq)
            if (
                stored is None
                or self._encode(self._decode(project_id, event.seq, stored)) != record
            ):
                raise TierRecordError(
                    f"compressed ledger record failed verification at {project_id}:{event.seq}"
                )
            self._store.remove_raw(project_id, event.seq)
        return len(self._store.raw_events(project_id)), len(
            self._store.compressed_records(project_id)
        )

    def get_event(self, project_id: UUID, seq: int) -> LedgerEvent | None:
        """Read raw first, then decompress and strictly decode the lower tier."""
        raw = next(
            (event for event in self._store.raw_events(project_id) if event.seq == seq), None
        )
        if raw is not None:
            return raw
        compressed = self._store.compressed_record(project_id, seq)
        if compressed is None:
            return None
        return self._decode(project_id, seq, compressed)

    def _decode(self, project_id: UUID, seq: int, compressed: bytes) -> LedgerEvent:
        """Decompress and strictly decode one lower-tier record."""
        try:
            event = self._records.from_fields(
                json.loads(self._codec.decompress(compressed).decode("utf-8"))
            )
        except Exception as exc:  # noqa: BLE001 - every codec reports corrupt bytes differently
            raise TierRecordError(
                f"invalid compressed ledger record at {project_id}:{seq}"
            ) from exc
        if event.project_id != project_id or event.seq != seq:
            raise TierRecordError(f"compressed ledger identity mismatch at {project_id}:{seq}")
        return event

    def get_range(self, project_id: UUID, from_seq: int, to_seq: int) -> Sequence[LedgerEvent]:
        """Return one ordered, deduplicated view across raw and compressed tiers."""
        if from_seq > to_seq:
            return ()
        events: dict[int, LedgerEvent] = {}
        for event in self._store.raw_events(project_id):
            if from_seq <= event.seq <= to_seq:
                events[event.seq] = event
        for seq, _ in self._store.compressed_records(project_id):
            if from_seq <= seq <= to_seq:
                decoded = self.get_event(project_id, seq)
                if decoded is not None:
                    events[seq] = decoded
        return tuple(events[seq] for seq in sorted(events))

    def _encode(self, event: LedgerEvent) -> bytes:
        fields = self._records.to_fields(event)
        return json.dumps(fields, sort_keys=True, separators=(",", ":")).encode("utf-8")
