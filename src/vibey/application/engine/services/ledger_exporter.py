# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Sequence
from operator import attrgetter
from pathlib import Path
from uuid import UUID

from vibey.application.engine.models.ledger_shard import LedgerShard
from vibey.application.engine.models.shard_header import ShardHeader
from vibey.application.engine.models.shard_holding import ShardHolding
from vibey.application.engine.services.interfaces.ledger_exporter_interface import (
    LedgerExporterInterface,
)
from vibey.application.engine.services.interfaces.ledger_reader_interface import (
    LedgerReaderInterface,
)
from vibey.application.engine.services.interfaces.ledger_shard_store_interface import (
    LedgerShardStoreInterface,
)
from vibey.application.engine.services.ledger_publication import LedgerPublication
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.services.interfaces.ledger_chain_interface import LedgerChainInterface
from vibey.domain.engine.services.interfaces.publication_policy_interface import (
    PublicationPolicyInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.ledger_chain import LedgerChain


class LedgerExporter(LedgerExporterInterface):
    """Reads one project's whole ledger and makes the shard the public may see."""

    def __init__(
        self,
        *,
        ledger: LedgerReaderInterface,
        store: LedgerShardStoreInterface,
        policy: PublicationPolicyInterface,
        chain: LedgerChainInterface = LedgerChain.ledger_chain(),
        tier: str = LedgerPublication.UNTIERED,
        shard_format: str = LedgerPublication.SHARD_FORMAT,
    ) -> None:
        self._ledger = ledger
        self._store = store
        self._policy = policy
        self._chain = chain
        self._tier = tier
        self._format = shard_format

    def shard(
        self, project_id: UUID, project_name: str, events: Sequence[LedgerEvent]
    ) -> LedgerShard:
        ordered = tuple(sorted(events, key=attrgetter("seq")))
        # Over every event, before the policy: the head anchors the ledger itself.
        verification = self._chain.verify(project_id, ordered)
        outcome = self._policy.apply(ordered)
        first = ordered[0].seq if ordered else None
        header = ShardHeader(
            format=self._format,
            project_id=project_id,
            project_name=project_name,
            holds=ShardHolding.FULL if first in (None, 1) else ShardHolding.WINDOW,
            tier=self._tier,
            ledger_first_seq=first,
            ledger_last_seq=ordered[-1].seq if ordered else None,
            ledger_event_count=len(ordered),
            chain_scheme=self._chain.scheme,
            chain_head=verification.head,
            chain_findings=len(verification.findings),
            policy_scheme=self._policy.rules.scheme,
            policy_fingerprint=self._policy.rules.fingerprint,
            published_count=len(outcome.records),
            published_digest_range=Ledger.digest_range(outcome.records),
            withheld=outcome.withheld,
            trimmed=outcome.trimmed,
            trims=outcome.trims,
        )
        return LedgerShard(header=header, records=outcome.records)

    async def export(self, project_id: UUID, project_name: str, out: Path) -> LedgerShard:
        events = await self._ledger.all_for_project(project_id)
        shard = self.shard(project_id, project_name, events)
        self._store.write(shard, out)
        return shard
