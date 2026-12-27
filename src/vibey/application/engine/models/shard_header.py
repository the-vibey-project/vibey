# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from vibey.application.engine.models.shard_holding import ShardHolding
from vibey.domain.engine.models.withheld_reason import WithheldReason
from vibey.domain.engine.services.interfaces.trim_counts_interface import TrimCountsInterface


@dataclass(frozen=True, slots=True)
class ShardHeader:
    """What a shard is, where it came from, and everything the policy withheld."""

    format: str
    project_id: UUID
    project_name: str
    holds: ShardHolding
    tier: str
    ledger_first_seq: int | None
    ledger_last_seq: int | None
    ledger_event_count: int
    chain_scheme: str
    chain_head: str
    chain_findings: int
    policy_scheme: str
    policy_fingerprint: str
    published_count: int
    published_digest_range: str
    withheld: Mapping[WithheldReason, int]
    trimmed: TrimCountsInterface
    trims: Mapping[UUID, TrimCountsInterface]

    @property
    def events_withheld(self) -> int:
        return sum(self.withheld.values())
