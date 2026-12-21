# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from datetime import UTC
from pathlib import Path
from types import MappingProxyType
from uuid import UUID

from vibey.application.engine.models.invalid_ledger_shard import InvalidLedgerShard
from vibey.application.engine.models.ledger_shard import LedgerShard
from vibey.application.engine.models.ledger_site_plan import LedgerSitePlan
from vibey.application.engine.services.interfaces.ledger_shard_store_interface import (
    LedgerShardStoreInterface,
)
from vibey.application.engine.services.interfaces.ledger_site_builder_interface import (
    LedgerSiteBuilderInterface,
)
from vibey.application.engine.services.interfaces.ledger_site_writer_interface import (
    LedgerSiteWriterInterface,
)
from vibey.application.engine.services.interfaces.search_tokenizer_interface import (
    SearchTokenizerInterface,
)
from vibey.application.engine.services.ledger_publication import LedgerPublication
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.withheld_reason import WithheldReason
from vibey.domain.engine.services.interfaces.ledger_record_codec_interface import (
    LedgerRecordCodecInterface,
)
from vibey.domain.engine.services.interfaces.trim_counts_interface import TrimCountsInterface
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.ledger_query import LedgerQuery
from vibey.domain.engine.services.ledger_record import LedgerRecord
from vibey.domain.engine.services.publication_policy import PublicationPolicy


class LedgerSiteBuilder(LedgerSiteBuilderInterface):
    """Checks a shard and lays out its static JSON surface. Needs no database."""

    def __init__(
        self,
        *,
        store: LedgerShardStoreInterface,
        writer: LedgerSiteWriterInterface,
        tokenizer: SearchTokenizerInterface | None = None,
        records: LedgerRecordCodecInterface = LedgerRecord.ledger_records(),
        shard_format: str = LedgerPublication.SHARD_FORMAT,
        site_format: str = LedgerPublication.SITE_FORMAT,
        self_actor: str = LedgerQuery.SELF_ACTOR,
        records_dir: str = LedgerPublication.DEFAULT_RECORDS_DIR,
        index_name: str = LedgerPublication.DEFAULT_INDEX_NAME,
        manifest_name: str = LedgerPublication.DEFAULT_MANIFEST_NAME,
    ) -> None:
        self._store = store
        self._writer = writer
        self._tokenizer: SearchTokenizerInterface = (
            tokenizer if tokenizer is not None else LedgerPublication.search_tokenizer()
        )
        self._records = records
        self._shard_format = shard_format
        self._site_format = site_format
        self._self_actor = self_actor
        self._records_dir = records_dir
        self._index_name = index_name
        self._manifest_name = manifest_name

    def build(self, source: Path, out: Path) -> LedgerSitePlan:
        plan = self.plan(self._store.read(source))
        self._writer.write(plan, out)
        return plan

    def plan(self, shard: LedgerShard) -> LedgerSitePlan:
        self._check(shard)
        header = shard.header
        records = shard.records
        documents: dict[str, Mapping[str, object]] = {}
        for position, event in enumerate(records):
            before = records[position - 1] if position else None
            after = records[position + 1] if position + 1 < len(records) else None
            documents[self._record_path(event.event_id)] = {
                "format": self._site_format,
                "project_id": str(header.project_id),
                "record": self._records.to_fields(event),
                "withheld": self._counts(
                    header.trims.get(event.event_id, PublicationPolicy.no_trim())
                ),
                "previous": self._neighbour(before),
                "next": self._neighbour(after),
            }
        documents[self._index_name] = {
            "format": self._site_format,
            "project_id": str(header.project_id),
            "records": [self._entry(event) for event in records],
        }
        documents[self._manifest_name] = self._manifest(shard)
        return LedgerSitePlan(shard=shard, documents=MappingProxyType(documents))

    def _check(self, shard: LedgerShard) -> None:
        header = shard.header
        if header.format != self._shard_format:
            raise InvalidLedgerShard(
                f"unsupported shard format {header.format!r}; this build reads "
                f"{self._shard_format!r}"
            )
        first, last = header.ledger_first_seq, header.ledger_last_seq
        seen: set[UUID] = set()
        previous: int | None = None
        for event in shard.records:
            where = f"record seq {event.seq}"
            if event.project_id != header.project_id:
                raise InvalidLedgerShard(
                    f"{where} belongs to project {event.project_id}, not {header.project_id}"
                )
            if previous is not None and event.seq <= previous:
                raise InvalidLedgerShard(
                    f"{where} follows seq {previous}; records must rise in seq order"
                )
            if first is None or last is None or not first <= event.seq <= last:
                raise InvalidLedgerShard(
                    f"{where} is outside the ledger range the header states ({first}..{last})"
                )
            if event.event_id in seen:
                raise InvalidLedgerShard(f"{where} repeats event id {event.event_id}")
            if Ledger.digest_event(event.payload) != event.digest:
                raise InvalidLedgerShard(f"{where}: its digest is not its payload's digest")
            seen.add(event.event_id)
            previous = event.seq
        if header.published_count != len(shard.records):
            raise InvalidLedgerShard(
                f"the header states {header.published_count} published record(s); "
                f"the shard holds {len(shard.records)}"
            )
        if header.ledger_event_count != header.published_count + header.events_withheld:
            raise InvalidLedgerShard(
                f"the header's counts do not add up: {header.ledger_event_count} event(s) "
                f"covered, {header.published_count} published, "
                f"{header.events_withheld} withheld"
            )
        if Ledger.digest_range(shard.records) != header.published_digest_range:
            raise InvalidLedgerShard(
                "the records' digest_range is not the one the header states; "
                "a record was changed, added or lost after export"
            )
        summed: TrimCountsInterface = PublicationPolicy.no_trim()
        for trim in header.trims.values():
            summed = summed.plus(trim)
        if self._counts(summed) != self._counts(header.trimmed):
            raise InvalidLedgerShard(
                "the header's per-record trims do not add up to its trimmed total"
            )
        strays = set(header.trims) - seen
        if strays:
            raise InvalidLedgerShard(
                f"the header counts trims for event(s) the shard does not hold: "
                f"{', '.join(sorted(map(str, strays)))}"
            )

    def _record_path(self, event_id: UUID) -> str:
        return f"{self._records_dir}/{event_id}.json"

    def _entry(self, event: LedgerEvent) -> dict[str, object]:
        return {
            "id": str(event.event_id),
            "seq": event.seq,
            "kind": event.kind.value,
            "phase": event.phase.value,
            "actor": event.engine_id.value if event.engine_id is not None else self._self_actor,
            "time": event.produced_at.astimezone(UTC).isoformat(),
            "digest": event.digest,
            "tokens": list(self._tokenizer.tokens(event.payload)),
        }

    @staticmethod
    def _neighbour(event: LedgerEvent | None) -> dict[str, object] | None:
        if event is None:
            return None
        return {"event_id": str(event.event_id), "seq": event.seq, "digest": event.digest}

    @staticmethod
    def _counts(trim: TrimCountsInterface) -> dict[str, int]:
        return {
            "fields": trim.fields,
            "paths": trim.paths,
            "emails": trim.emails,
            "credentials": trim.credentials,
        }

    def _manifest(self, shard: LedgerShard) -> dict[str, object]:
        header = shard.header
        records = shard.records
        withheld = header.events_withheld
        return {
            "format": self._site_format,
            "shard_format": header.format,
            "project": {"project_id": str(header.project_id), "name": header.project_name},
            "holds": header.holds.value,
            "tier": header.tier,
            "seq_range": {
                "first": header.ledger_first_seq,
                "last": header.ledger_last_seq,
                "events": header.ledger_event_count,
            },
            "published": {
                "records": header.published_count,
                "first_seq": records[0].seq if records else None,
                "last_seq": records[-1].seq if records else None,
            },
            "digest_range": header.published_digest_range,
            "chain": {
                "scheme": header.chain_scheme,
                "head": header.chain_head,
                "head_seq": header.ledger_last_seq,
                "verified": header.chain_findings == 0,
                "findings": header.chain_findings,
            },
            "policy": {"scheme": header.policy_scheme, "fingerprint": header.policy_fingerprint},
            "withheld": {
                "events": withheld,
                "by_reason": {
                    reason.value: header.withheld.get(reason, 0) for reason in WithheldReason
                },
                **self._counts(header.trimmed),
            },
            "statement": f"{withheld} event{'' if withheld == 1 else 's'} withheld by policy",
            "documents": {
                "index": self._index_name,
                "records": f"{self._records_dir}/{{event_id}}.json",
            },
        }
