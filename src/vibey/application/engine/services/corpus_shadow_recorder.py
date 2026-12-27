# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""DESIGN research's shadow read of the local corpus (ADR-0141).

The packet is recorded on the ledger as evidence and given to nothing. A corpus that cannot
be read is recorded as `error` and never fails the research it shadows. Given a meter, each
compile is also measured for its latency (8.g).
"""

from __future__ import annotations

from collections.abc import Awaitable

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.design_event import DesignEvent
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.corpus_meter_interface import (
    CorpusMeterInterface,
)
from vibey.application.engine.services.interfaces.corpus_packet_source_interface import (
    CorpusPacketSourceInterface,
)
from vibey.application.engine.services.interfaces.corpus_shadow_recorder_interface import (
    CorpusShadowRecorderInterface,
)
from vibey.application.engine.services.interfaces.design_ledger_interface import (
    DesignLedgerInterface,
)
from vibey.application.engine.services.research_context import ResearchContext
from vibey.domain.engine.models.corpus_config import CorpusConfig
from vibey.domain.engine.models.corpus_packet import CorpusPacket
from vibey.domain.engine.models.corpus_source import CorpusSource
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.shadow_evidence import ShadowEvidence


class CorpusShadowRecorder(CorpusShadowRecorderInterface):
    def __init__(
        self,
        *,
        ledger: DesignLedgerInterface,
        source: CorpusPacketSourceInterface,
        clock: ClockInterface,
        config: CorpusConfig,
        meter: CorpusMeterInterface | None = None,
    ) -> None:
        self._ledger = ledger
        self._source = source
        self._clock = clock
        self._config = config
        self._meter = meter

    async def record(self, job: JobRecord, topic: str) -> None:
        events = await self._ledger.all_for_project(job.project_id)
        query = f"{topic} {ResearchContext.research_context(events)}"
        payload: dict[str, object] = {
            "artifact_type": ShadowEvidence.CORPUS_PACKET,
            "mode": self._config.mode.value,
            "topic": topic,
        }
        try:
            packet = await self._packet(query)
        except (OSError, ValueError) as error:
            payload |= {"status": "error", "detail": str(error)[:1_000]}
        else:
            payload |= {"status": "ok" if packet.passages else "empty", **packet.to_payload()}
        event = DesignEvent(
            kind=EventKind.ARTIFACT_PRODUCED,
            provenance=Provenance.UNTRUSTED,
            produced_at=self._clock.now(),
            payload=payload,
        )
        # No engine id: no engine retrieved this.
        await self._ledger.append(job.project_id, job.cycle, job.id, None, event)

    async def _packet(self, query: str) -> CorpusPacket:
        def compiled() -> Awaitable[CorpusPacket]:
            return self._source.packet(
                query,
                max_passages=self._config.max_passages,
                budget_chars=self._config.budget_chars,
            )

        if self._meter is None:
            return await compiled()
        return await self._meter.packet(CorpusSource.WIKIPEDIA.value, compiled)
