# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from types import MappingProxyType
from uuid import UUID

from vibey.application.engine.models.invalid_ledger_shard import InvalidLedgerShard
from vibey.application.engine.models.shard_header import ShardHeader
from vibey.application.engine.models.shard_holding import ShardHolding
from vibey.domain.engine.models.withheld_reason import WithheldReason
from vibey.domain.engine.services.interfaces.trim_counts_interface import TrimCountsInterface
from vibey.domain.engine.services.trim_counts import TrimCounts
from vibey.infrastructure.engine.services.interfaces.shard_header_codec_interface import (
    ShardHeaderCodecInterface,
)


class ShardHeaderCodec(ShardHeaderCodecInterface):
    """The header on a shard's first line, as a JSON object and back."""

    def to_document(self, header: ShardHeader) -> dict[str, object]:
        return {
            "format": header.format,
            "project_id": str(header.project_id),
            "project_name": header.project_name,
            "holds": header.holds.value,
            "tier": header.tier,
            "ledger": {
                "first_seq": header.ledger_first_seq,
                "last_seq": header.ledger_last_seq,
                "event_count": header.ledger_event_count,
            },
            "chain": {
                "scheme": header.chain_scheme,
                "head": header.chain_head,
                "findings": header.chain_findings,
            },
            "policy": {"scheme": header.policy_scheme, "fingerprint": header.policy_fingerprint},
            "published": {
                "count": header.published_count,
                "digest_range": header.published_digest_range,
            },
            "withheld": {
                "events": {
                    reason.value: header.withheld.get(reason, 0) for reason in WithheldReason
                },
                **self._trim_document(header.trimmed),
            },
            "trims": {
                str(event_id): self._trim_document(trim) for event_id, trim in header.trims.items()
            },
        }

    def from_document(self, document: object) -> ShardHeader:
        root = self._object(document, "shard")
        ledger = self._object(root.get("ledger"), "shard.ledger")
        chain = self._object(root.get("chain"), "shard.chain")
        policy = self._object(root.get("policy"), "shard.policy")
        published = self._object(root.get("published"), "shard.published")
        withheld = self._object(root.get("withheld"), "shard.withheld")
        trims = self._object(root.get("trims"), "shard.trims")
        return ShardHeader(
            format=self._text(root, "format", "shard"),
            project_id=self._uuid(self._text(root, "project_id", "shard"), "shard.project_id"),
            project_name=self._text(root, "project_name", "shard"),
            holds=self._holding(self._text(root, "holds", "shard")),
            tier=self._text(root, "tier", "shard"),
            ledger_first_seq=self._optional_count(ledger, "first_seq", "shard.ledger"),
            ledger_last_seq=self._optional_count(ledger, "last_seq", "shard.ledger"),
            ledger_event_count=self._count(ledger, "event_count", "shard.ledger"),
            chain_scheme=self._text(chain, "scheme", "shard.chain"),
            chain_head=self._text(chain, "head", "shard.chain"),
            chain_findings=self._count(chain, "findings", "shard.chain"),
            policy_scheme=self._text(policy, "scheme", "shard.policy"),
            policy_fingerprint=self._text(policy, "fingerprint", "shard.policy"),
            published_count=self._count(published, "count", "shard.published"),
            published_digest_range=self._text(published, "digest_range", "shard.published"),
            withheld=self._reasons(withheld.get("events")),
            trimmed=self._trim(withheld, "shard.withheld"),
            trims=MappingProxyType(
                {
                    self._uuid(key, f"shard.trims key {key!r}"): self._trim(
                        self._object(value, f"shard.trims.{key}"), f"shard.trims.{key}"
                    )
                    for key, value in trims.items()
                }
            ),
        )

    @staticmethod
    def _trim_document(trim: TrimCountsInterface) -> dict[str, int]:
        from vibey.infrastructure.engine.services.static_export import StaticExport

        return {name: getattr(trim, name) for name in StaticExport._TRIM_FIELDS}

    def _trim(self, table: dict[str, object], where: str) -> TrimCounts:
        from vibey.infrastructure.engine.services.static_export import StaticExport

        return TrimCounts(
            **{name: self._count(table, name, where) for name in StaticExport._TRIM_FIELDS}
        )

    def _reasons(self, value: object) -> MappingProxyType[WithheldReason, int]:
        events = self._object(value, "shard.withheld.events")
        known = {reason.value for reason in WithheldReason}
        if set(events) != known:
            raise InvalidLedgerShard(
                "shard.withheld.events must count exactly these reasons: "
                f"{', '.join(sorted(known))}; it has {', '.join(sorted(events)) or 'none'}"
            )
        return MappingProxyType(
            {
                reason: self._count(events, reason.value, "shard.withheld.events")
                for reason in WithheldReason
            }
        )

    @staticmethod
    def _object(value: object, where: str) -> dict[str, object]:
        if not isinstance(value, dict):
            raise InvalidLedgerShard(f"{where} must be a JSON object")
        return value

    @staticmethod
    def _text(table: dict[str, object], key: str, where: str) -> str:
        value = table.get(key)
        if not isinstance(value, str):
            raise InvalidLedgerShard(f"{where}.{key} must be a string")
        return value

    @staticmethod
    def _count(table: dict[str, object], key: str, where: str) -> int:
        value = table.get(key)
        # bool is an int subclass; `true` is not a count.
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise InvalidLedgerShard(f"{where}.{key} must be a whole number, 0 or more")
        return value

    def _optional_count(self, table: dict[str, object], key: str, where: str) -> int | None:
        return None if table.get(key) is None else self._count(table, key, where)

    @staticmethod
    def _uuid(text: str, where: str) -> UUID:
        try:
            return UUID(text)
        except ValueError as exc:
            raise InvalidLedgerShard(f"{where} is not a UUID: {text!r}") from exc

    @staticmethod
    def _holding(text: str) -> ShardHolding:
        try:
            return ShardHolding(text)
        except ValueError as exc:
            raise InvalidLedgerShard(
                f"shard.holds is {text!r}; it must be one of "
                f"{', '.join(holding.value for holding in ShardHolding)}"
            ) from exc
