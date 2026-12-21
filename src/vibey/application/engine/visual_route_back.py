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

from dataclasses import dataclass

from vibey.application.engine.design import DesignEvent
from vibey.application.engine.dto import EnqueueRequest, JobRecord
from vibey.application.engine.interfaces.ledger import DesignLedger
from vibey.application.engine.interfaces.projects import ProjectStore, ProjectTransitioner
from vibey.application.engine.ports import Clock, JobRepository
from vibey.application.engine.worker import Failure, Outcome
from vibey.domain.engine.effort import Effort
from vibey.domain.engine.job import FailureClass, idempotency_key
from vibey.domain.engine.ledger import EventKind, Provenance
from vibey.domain.engine.phase import (
    ALLOWED,
    Phase,
    PhaseState,
    TransitionEvidence,
    TransitionRequest,
    evaluate_transition,
)

ROUTE_GUARD = "visual direction rejected"


@dataclass(frozen=True, slots=True)
class RoutedBack:
    cycle: int
    already: bool


class VisualRouteBack:
    def __init__(
        self,
        *,
        projects: ProjectStore,
        transitions: ProjectTransitioner,
        ledger: DesignLedger,
        jobs: JobRepository,
        clock: Clock,
    ) -> None:
        self._projects = projects
        self._transitions = transitions
        self._ledger = ledger
        self._jobs = jobs
        self._clock = clock

    async def route(self, job: JobRecord, *, feedback: str) -> RoutedBack | Outcome:
        project = await self._projects.get(job.project_id)
        if project is None:
            return Failure(FailureClass.WORK, "unknown project")
        next_cycle = job.cycle + 1
        moved = project.phase is Phase.DESIGN and project.cycle >= next_cycle
        if not moved:
            state = PhaseState(project.phase, project.cycle, project.max_cycles, project.updated_at)
            outcome = evaluate_transition(
                state,
                TransitionRequest(
                    Phase.DESIGN, ROUTE_GUARD, TransitionEvidence(visual_direction_rejected=True)
                ),
            )
            if outcome != ALLOWED:
                return Failure(FailureClass.WORK, "; ".join(outcome.violations))
            await self._record_rejection(job, feedback)
            await self._transitions.transition(
                job.project_id,
                expected=Phase.VISUAL_DESIGN,
                to=Phase.DESIGN,
                cycle=next_cycle,
                guard=ROUTE_GUARD,
            )
        await self._jobs.enqueue(
            EnqueueRequest(
                project_id=job.project_id,
                cycle=next_cycle,
                phase=Phase.DESIGN,
                kind="design.interview",
                idempotency_key=idempotency_key(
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
