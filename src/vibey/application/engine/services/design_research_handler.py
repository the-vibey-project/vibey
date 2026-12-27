# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""``design.research`` handler with forced untrusted provenance.

A provider that can obtain no evidence refuses rather than invent a source. What the job
does then is `[design.research] on_unavailable`: park a `research_evidence` gate for a
person (`gate`, the default), or record the topic as not researched and succeed
(`record_gap`) -- a `ResearchGapRecorded` event, never a fabricated `ResearchResult`.
"""

from __future__ import annotations

from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.research_result import ResearchResult
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.design import Design
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.contextual_research_provider_interface import (
    ContextualResearchProviderInterface,
)
from vibey.application.engine.services.interfaces.corpus_shadow_recorder_interface import (
    CorpusShadowRecorderInterface,
)
from vibey.application.engine.services.interfaces.design_ledger_interface import (
    DesignLedgerInterface,
)
from vibey.application.engine.services.interfaces.design_research_handler_interface import (
    DesignResearchHandlerInterface,
)
from vibey.application.engine.services.interfaces.research_gap_records_interface import (
    ResearchGapRecordsInterface,
)
from vibey.application.engine.services.interfaces.research_provider_interface import (
    ResearchProviderInterface,
)
from vibey.application.engine.services.research_context import ResearchContext
from vibey.application.engine.services.research_gap_records import ResearchGapRecords
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.research_on_unavailable import ResearchOnUnavailable
from vibey.domain.engine.models.sovereign_research_unavailable import SovereignResearchUnavailable
from vibey.domain.engine.services.research_gap import ResearchGap


class DesignResearchHandler(DesignResearchHandlerInterface):
    RESEARCH_EVIDENCE_GATE_KIND = "research_evidence"

    EVIDENCE_DIR_ENV = "VIBEY_EVIDENCE_DIR"

    def __init__(
        self,
        *,
        ledger: DesignLedgerInterface,
        researcher: ResearchProviderInterface,
        clock: ClockInterface,
        engine_id: EngineId | None,
        on_unavailable: ResearchOnUnavailable = ResearchGap.DEFAULT_RESEARCH_ON_UNAVAILABLE,
        gaps: ResearchGapRecordsInterface = ResearchGapRecords.research_gap_records(),
        corpus_shadow: CorpusShadowRecorderInterface | None = None,
    ) -> None:
        self._corpus_shadow = corpus_shadow
        self._ledger = ledger
        self._researcher = researcher
        self._clock = clock
        self._engine_id = engine_id
        self._on_unavailable = on_unavailable
        self._gaps = gaps

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != "design.research":
            return Failure(FailureClass.VIBEY, "expected design.research job")
        topic = str(job.payload.get("topic", "")).strip()
        if not topic:
            return Failure(FailureClass.WORK, "design.research requires a topic")
        if self._corpus_shadow is not None:
            # Before the provider: the offline packet is recorded even when research stops.
            await self._corpus_shadow.record(job, topic)
        try:
            result = await self._research(job, topic)
        except SovereignResearchUnavailable as refusal:
            if self._records_gap(refusal):
                return await self._record_gap(job, topic, refusal)
            # Parked on the first attempt, never retried. Before this the refusal
            # surfaced as a generic VIBEY failure: six silent retries with backoff, then
            # an `attempts_exhausted` gate asking for more attempts -- none of which could
            # ever succeed, because nothing about the next try would be different until a
            # human supplied the reading. Doctrine 10 wants the floor declared at the
            # moment it is known; this is that moment.
            return Park(
                HumanGateRequest(
                    kind=DesignResearchHandler.RESEARCH_EVIDENCE_GATE_KIND,
                    prompt=self._evidence_prompt(topic, refusal),
                )
            )
        event = Design.research_event(result, now=self._clock.now())
        await self._ledger.append(job.project_id, job.cycle, job.id, self._engine_id, event)
        return Success({"topic": topic, "source": result.source})

    def _records_gap(self, refusal: SovereignResearchUnavailable) -> bool:
        """Whether this refusal becomes a recorded gap instead of a gate.

        Only when the operator declared `record_gap`, and only for an absence of evidence.
        Reading that was supplied and cannot be attributed is an operator's mistake to fix:
        recording it as "not researched" would silently set their material aside.
        """
        return (
            self._on_unavailable is ResearchOnUnavailable.RECORD_GAP
            and not refusal.evidence_supplied
        )

    async def _research(self, job: JobRecord, topic: str) -> ResearchResult:
        """The provider's research, told what the project is about when it can use that.

        A provider that takes context (a web search needs more than `prior-art`) is given the
        intake's objective from the ledger; every other provider is called as before and the
        ledger is not even read."""
        if isinstance(self._researcher, ContextualResearchProviderInterface):
            events = await self._ledger.all_for_project(job.project_id)
            return await self._researcher.research_with_context(
                topic, ResearchContext.research_context(events)
            )
        return await self._researcher.research(topic)

    async def _record_gap(
        self, job: JobRecord, topic: str, refusal: SovereignResearchUnavailable
    ) -> Queue.Outcome:
        gap = ResearchGap(topic=topic, reason=refusal.detail)
        event = self._gaps.event(gap, now=self._clock.now(), cycle=job.cycle)
        await self._ledger.append(job.project_id, job.cycle, job.id, self._engine_id, event)
        # No `source` key: there is none, and a result shaped like research would invite a
        # reader to treat it as research.
        return Success({"topic": topic, "researched": False, "gap": gap.reason})

    def _evidence_prompt(self, topic: str, refusal: SovereignResearchUnavailable) -> str:
        if refusal.evidence_name is None:
            remedy = (
                "No evidence file can match this topic, so the remedy is a provider that "
                "can retrieve the reading itself (for example `--provider claudeloop`); "
                "answer this gate once the worker runs one to retry the research."
            )
        else:
            remedy = (
                f"Put the reading at `{refusal.evidence_name}` in the directory "
                f"{DesignResearchHandler.EVIDENCE_DIR_ENV} names for this worker -- first line "
                "`source: <where it came from>`, then the text -- and answer this gate "
                "to run the research again."
            )
        if not refusal.evidence_supplied:
            # Said only for an absence: a supplied file that cannot be attributed is fixed,
            # never skipped, whatever the policy.
            remedy += (
                " Or, to let DESIGN proceed without this reading, declare "
                f'`[design.research] on_unavailable = "{ResearchOnUnavailable.RECORD_GAP}"` '
                "for the worker and answer this gate: the topic is then recorded as not "
                "researched, and the spec says so."
            )
        return (
            f"design.research stopped on {topic!r} rather than invent a source. "
            f"{refusal.detail}\n\n{remedy} Any answer retries, for example "
            "`vibey answer GATE_ID --raw '{}'`."
        )
