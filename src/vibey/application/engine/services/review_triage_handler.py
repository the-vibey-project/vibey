# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Durable ``review.triage`` handler (M7 task 7.4 & 7.5).

Performs severity x ambiguity classification on open findings:
- Severity: CRITICAL, HIGH, MEDIUM, LOW.
- Ambiguity: CLEAR (all 4 conjunctive conditions met) vs NEEDS_CLARIFICATION.
- Evaluates next_phase_after_review from domain/phase.py:
  - If no findings: routes to DONE and enqueues ``review.deployment_choice``.
  - If CLEAR findings only: fast loop-back to BUILD (enqueues ``build.plan``).
  - If any NEEDS_CLARIFICATION or strict: routes to DESIGN (enqueues ``design.interview``).
- Increments the cycle and updates project state on loop-back.
- Critical findings unconditionally require Effort.MAX.
"""

from collections.abc import Mapping, Sequence
from dataclasses import replace

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.design_spec_reader_interface import (
    DesignSpecReaderInterface,
)
from vibey.application.engine.services.interfaces.design_spec_repository_interface import (
    DesignSpecRepositoryInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.phase_ledger_interface import PhaseLedgerInterface
from vibey.application.engine.services.interfaces.project_transitioner_interface import (
    ProjectTransitionerInterface,
)
from vibey.application.engine.services.interfaces.review_triage_handler_interface import (
    ReviewTriageHandlerInterface,
)
from vibey.domain.engine.models.direct_build import DirectBuild
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.finding_delta import FindingDelta
from vibey.domain.engine.models.finding_ref import FindingRef
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.severity import Severity
from vibey.domain.engine.services.effort_support import EffortSupport
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.phase_support import PhaseSupport
from vibey.domain.engine.services.projections import Projections
from vibey.domain.engine.services.review import Review


class ReviewTriageHandler(ReviewTriageHandlerInterface):
    def __init__(
        self,
        *,
        ledger: PhaseLedgerInterface,
        specs: DesignSpecReaderInterface,
        jobs: JobRepositoryInterface,
        clock: ClockInterface,
        projects: ProjectTransitionerInterface | object = None,
        spec_store: DesignSpecRepositoryInterface | None = None,
    ) -> None:
        self._ledger = ledger
        self._specs = specs
        self._jobs = jobs
        self._clock = clock
        self._projects = projects
        self._spec_store = spec_store

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != "review.triage":
            return Failure(FailureClass.VIBEY, "expected review.triage job")

        events = await self._ledger.all_for_project(job.project_id)
        spec = await self._specs.load(job.project_id, job.cycle)
        deltas = Projections.build_deltas(events)
        decisions = Projections.build_decision_log(events)

        open_findings = [f for f in deltas.findings if not f.resolved]

        if not open_findings:
            # Route to DONE / deployment choice
            await self._jobs.enqueue(
                EnqueueRequest(
                    project_id=job.project_id,
                    cycle=job.cycle,
                    phase=Phase.REVIEW,
                    kind="review.deployment_choice",
                    idempotency_key=Job.idempotency_key(
                        job.project_id, job.cycle, "review.deployment_choice", str(job.id)
                    ),
                    requirement={"effort": Effort.LOW.name.lower()},
                )
            )
            return Success(
                {
                    "triaged_count": 0,
                    "next_phase": Phase.DONE.value,
                    "has_critical": False,
                }
            )

        triaged_refs: list[FindingRef] = []
        for finding in open_findings:
            ref = Review.triage_finding(
                finding.finding_id,
                finding.text,
                spec=spec,
                decisions=decisions,
            )
            triaged_refs.append(ref)

        effort = EffortSupport.triage_required_effort(triaged_refs)
        has_critical = any(f.severity is Severity.CRITICAL for f in triaged_refs)
        strict_loopback = bool(job.payload.get("strict_loopback", False))
        next_phase = PhaseSupport.next_phase_after_review(
            triaged_refs, strict_loopback=strict_loopback
        )

        next_cycle = job.cycle + 1
        if self._projects is not None and hasattr(self._projects, "transition"):
            await self._projects.transition(
                job.project_id,
                expected=Phase.REVIEW,
                to=next_phase,
                cycle=next_cycle,
            )

        if next_phase is Phase.DESIGN:
            await self._jobs.enqueue(
                EnqueueRequest(
                    project_id=job.project_id,
                    cycle=next_cycle,
                    phase=Phase.DESIGN,
                    kind="design.interview",
                    idempotency_key=Job.idempotency_key(
                        job.project_id, next_cycle, "design.interview", str(job.id)
                    ),
                    requirement={"effort": effort.name.lower()},
                )
            )
        else:
            # The earlier `if not open_findings:` branch already returns for
            # Phase.DONE, so by this point next_phase can only be DESIGN or
            # BUILD -- next_phase_after_review's DONE case is unreachable
            # here (findings is guaranteed non-empty).
            #
            # The fast loop-back re-decomposes at cycle+1, but the spec store
            # is cycle-scoped and cycle+1 has none -- carry the accepted spec
            # forward explicitly (an auditable save, never a silent loader
            # fallback). The DESIGN path deliberately does not carry: a
            # design re-run produces a new spec.
            if self._spec_store is not None and spec is not None:
                await self._spec_store.save(job.project_id, next_cycle, spec)
            carried = await self._carried(job, open_findings)
            await self._jobs.enqueue(
                EnqueueRequest(
                    project_id=job.project_id,
                    cycle=next_cycle,
                    phase=Phase.BUILD,
                    kind="build.plan",
                    payload=carried,
                    idempotency_key=Job.idempotency_key(
                        job.project_id, next_cycle, "build.plan", str(job.id)
                    ),
                    requirement={"effort": effort.name.lower()},
                )
            )

        return Success(
            {
                "triaged_count": len(triaged_refs),
                "next_phase": next_phase.value,
                "has_critical": has_critical,
            }
        )

    async def _carried(self, job: JobRecord, findings: Sequence[FindingDelta]) -> dict[str, object]:
        """A direct build (`vibey new --build`) stays one: its request goes to the next cycle
        with what REVIEW found, since no planner will read the findings for it."""
        for kind in ("build.plan", "build.decompose"):
            for record in await self._jobs.list_for_cycle(
                job.project_id, cycle=job.cycle, kind=kind
            ):
                raw = record.payload.get(DirectBuild.PAYLOAD_KEY)
                if isinstance(raw, Mapping):
                    direct = replace(
                        DirectBuild.from_payload(raw),
                        findings=tuple(f"REVIEW found: {each.text}" for each in findings),
                    )
                    return {DirectBuild.PAYLOAD_KEY: direct.to_payload()}
        return {}
