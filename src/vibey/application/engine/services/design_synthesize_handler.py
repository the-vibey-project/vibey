# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Synthesis and final publication handlers for DESIGN."""

from dataclasses import replace

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.design_ledger_interface import (
    DesignLedgerInterface,
)
from vibey.application.engine.services.interfaces.design_spec_repository_interface import (
    DesignSpecRepositoryInterface,
)
from vibey.application.engine.services.interfaces.design_synthesize_handler_interface import (
    DesignSynthesizeHandlerInterface,
)
from vibey.application.engine.services.interfaces.research_gap_records_interface import (
    ResearchGapRecordsInterface,
)
from vibey.application.engine.services.interfaces.spec_synthesizer_interface import (
    SpecSynthesizerInterface,
)
from vibey.application.engine.services.research_gap_records import ResearchGapRecords
from vibey.domain.engine.models.failure_class import FailureClass


class DesignSynthesizeHandler(DesignSynthesizeHandlerInterface):
    def __init__(
        self,
        *,
        ledger: DesignLedgerInterface,
        synthesizer: SpecSynthesizerInterface,
        specs: DesignSpecRepositoryInterface,
        gaps: ResearchGapRecordsInterface = ResearchGapRecords.research_gap_records(),
    ) -> None:
        self._ledger = ledger
        self._synthesizer = synthesizer
        self._specs = specs
        self._gaps = gaps

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != "design.synthesize":
            return Failure(FailureClass.VIBEY, "expected design.synthesize job")
        events = await self._ledger.all_for_project(job.project_id)
        spec = await self._synthesizer.synthesize(events)
        violations = spec.is_buildable()
        if violations:
            return Failure(FailureClass.WORK, "; ".join(violations))
        # The gaps come from the ledger, not the model: whatever the synthesizer wrote, the
        # spec states every topic this cycle did not research, so REVIEW and a person see
        # the gap rather than a silence.
        gaps = self._gaps.gaps(events, cycle=job.cycle)
        spec = replace(spec, research_gaps=gaps)
        await self._specs.save(job.project_id, job.cycle, spec)
        return Success(
            {
                "acceptance_criteria": len(spec.criteria),
                "research_gaps": [gap.topic for gap in gaps],
            }
        )
