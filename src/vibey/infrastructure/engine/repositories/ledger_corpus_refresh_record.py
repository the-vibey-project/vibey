# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Corpus refreshes on the ledger (7.c, #1608). A corpus belongs to no one project, so
its events go to the fleet ledger project."""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from vibey.domain.engine.models.dump_release import DumpRelease
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.delivery_correlation import DeliveryCorrelation
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.ledger_query import LedgerQuery
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.ledger_corpus_refresh_record_interface import (
    LedgerCorpusRefreshRecordInterface,
)

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
    from vibey.application.engine.services.interfaces.ledger_search_interface import (
        LedgerSearchInterface,
    )
    from vibey.infrastructure.engine.repositories.interfaces.fleet_ledger_project_interface import (
        FleetLedgerProjectInterface,
    )
    from vibey.infrastructure.engine.repositories.interfaces.postgres_ledger_repository_interface import (
        PostgresLedgerRepositoryInterface,
    )


class LedgerCorpusRefreshRecord(LedgerCorpusRefreshRecordInterface):
    def __init__(
        self,
        ledger: PostgresLedgerRepositoryInterface,
        search: LedgerSearchInterface,
        fleet: FleetLedgerProjectInterface,
        clock: ClockInterface,
    ) -> None:
        self._ledger = ledger
        self._search = search
        self._fleet = fleet
        self._clock = clock

    async def latest(self, corpus: str) -> DumpRelease | None:
        project_id = await self._fleet.ensure()
        # The text is the payload's own `"corpus"` member as jsonb renders it; a corpus
        # name is a slug, so it needs no escaping and cannot match another name.
        found = await self._search.search(
            project_id,
            LedgerQuery(
                kinds=frozenset({EventKind.CORPUS_REFRESHED}),
                text=f'"corpus": "{corpus}"',
                limit=1,
            ),
        )
        if not found.events:
            return None
        payload = found.events[-1].payload
        return DumpRelease(
            corpus=corpus,
            dumped_on=date.fromisoformat(str(payload["dumped_on"])),
            digest=str(payload["digest"]),
        )

    async def record(self, release: DumpRelease, previous: DumpRelease | None) -> None:
        project_id = await self._fleet.ensure()
        payload: dict[str, object] = {
            "corpus": release.corpus,
            "dumped_on": release.dumped_on.isoformat(),
            "digest": release.digest,
            "previous_dumped_on": None if previous is None else previous.dumped_on.isoformat(),
            "previous_digest": None if previous is None else previous.digest,
        }
        await self._ledger.append(
            LedgerEventDraft(
                project_id=project_id,
                cycle=1,
                phase=Phase.DONE,
                kind=EventKind.CORPUS_REFRESHED,
                engine_id=None,
                job_id=None,
                causation_id=None,
                correlation_id=DeliveryCorrelation().for_project(project_id).value,
                provenance=Provenance.TRUSTED,
                produced_at=self._clock.now(),
                payload=payload,
                digest=Ledger.digest_event(payload),
            )
        )
