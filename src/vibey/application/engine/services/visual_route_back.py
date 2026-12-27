# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The route from the visual stage back to phase ① DESIGN (plan section 14.1).

A review that rejects the visual direction -- not one asset, the whole direction -- means
the specification did not settle something the visuals depend on. The stage must not paper
over that with a regenerated screen: it records why on the ledger, takes the guarded
``VISUAL_DESIGN -> DESIGN`` edge into a new cycle and queues the design interview there,
where the accepted spec and the visual opt-in are decided afresh.

Replay-safe: the move is a compare-and-set, the rejection is written once per cycle, and
the interview job is keyed, so a worker that died between any two of them finishes the
route on the next delivery instead of repeating it.
"""

from __future__ import annotations

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.design_event import DesignEvent
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.routed_back import RoutedBack
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.design_ledger_interface import (
    DesignLedgerInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.project_store_interface import (
    ProjectStoreInterface,
)
from vibey.application.engine.services.interfaces.project_transitioner_interface import (
    ProjectTransitionerInterface,
)
from vibey.application.engine.services.interfaces.visual_route_back_interface import (
    VisualRouteBackInterface,
)
from vibey.domain.engine.contracts.transition_request import TransitionRequest
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.phase_state import PhaseState
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.transition_evidence import TransitionEvidence
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.phase_support import PhaseSupport


class VisualRouteBack(VisualRouteBackInterface):
    ROUTE_GUARD = "visual direction rejected"

    def __init__(
        self,
        *,
        projects: ProjectStoreInterface,
        transitions: ProjectTransitionerInterface,
        ledger: DesignLedgerInterface,
        jobs: JobRepositoryInterface,
        clock: ClockInterface,
    ) -> None:
        self._projects = projects
        self._transitions = transitions
        self._ledger = ledger
        self._jobs = jobs
        self._clock = clock

    async def route(self, job: JobRecord, *, feedback: str) -> RoutedBack | Queue.Outcome:
        project = await self._projects.get(job.project_id)
        if project is None:
            return Failure(FailureClass.WORK, "unknown project")
        next_cycle = job.cycle + 1
        moved = project.phase is Phase.DESIGN and project.cycle >= next_cycle
        if not moved:
            state = PhaseState(project.phase, project.cycle, project.max_cycles, project.updated_at)
            outcome = PhaseSupport.evaluate_transition(
                state,
                TransitionRequest(
                    Phase.DESIGN,
                    VisualRouteBack.ROUTE_GUARD,
                    TransitionEvidence(visual_direction_rejected=True),
                ),
            )
            if outcome != PhaseSupport.ALLOWED:
                return Failure(FailureClass.WORK, "; ".join(outcome.violations))
            await self._record_rejection(job, feedback)
            await self._transitions.transition(
                job.project_id,
                expected=Phase.VISUAL_DESIGN,
                to=Phase.DESIGN,
                cycle=next_cycle,
                guard=VisualRouteBack.ROUTE_GUARD,
            )
        await self._jobs.enqueue(
            EnqueueRequest(
                project_id=job.project_id,
                cycle=next_cycle,
                phase=Phase.DESIGN,
                kind="design.interview",
                idempotency_key=Job.idempotency_key(
                    job.project_id, next_cycle, "design.interview", f"visual-route:{job.cycle}"
                ),
                requirement={"effort": Effort.HIGH.name.lower()},
            )
        )
        return RoutedBack(next_cycle, already=moved)

    async def _record_rejection(self, job: JobRecord, feedback: str) -> None:
        events = await self._ledger.all_for_project(job.project_id)
        if any(
            event.kind is EventKind.VISUAL_DIRECTION_REJECTED
            and event.payload.get("cycle") == job.cycle
            for event in events
        ):
            return
        await self._ledger.append(
            job.project_id,
            job.cycle,
            job.id,
            None,
            DesignEvent(
                kind=EventKind.VISUAL_DIRECTION_REJECTED,
                provenance=Provenance.TRUSTED,
                produced_at=self._clock.now(),
                payload={"cycle": job.cycle, "feedback": feedback},
            ),
        )
