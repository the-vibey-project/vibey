# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Accepts a synthesized DESIGN spec using real ledger-derived guard evidence.

`vibey design accept` is also the explicit `DESIGN -> VISUAL_DESIGN` / `DESIGN
-> BUILD` choice gate from phase-protocols.md section 1.5: the caller states
`visual_choice` up front (there is no interactive park/answer round trip yet
-- see the CLI's `--visual/--no-visual` flag), the choice is ledgered as
`VisualDesignOptedIn`/`VisualDesignDeclined` before the phase transitions, and
silence is never treated as consent because the default is DECLINED, not
OPTED_IN.

What is accepted is the finished spec, not the interview: while any DESIGN job of
the cycle (research, synthesis, spec) is unsettled the guard refuses, because a
`spec.json` present before synthesis ran is not this cycle's -- it can be a stale
file the repository carried in -- and `build.decompose` would plan from it.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.models.design_event import DesignEvent
from vibey.application.engine.services.build_kickoff import BuildKickoff
from vibey.application.engine.services.design_spec_support import DesignSpecSupport
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.design_acceptance_service_interface import (
    DesignAcceptanceServiceInterface,
)
from vibey.application.engine.services.interfaces.design_ledger_interface import (
    DesignLedgerInterface,
)
from vibey.application.engine.services.interfaces.design_spec_repository_interface import (
    DesignSpecRepositoryInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.project_store_interface import (
    ProjectStoreInterface,
)
from vibey.domain.engine.contracts.transition_request import TransitionRequest
from vibey.domain.engine.models.direct_build import DirectBuild
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.phase_state import PhaseState
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.visual_decision import VisualDecision
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.phase_support import PhaseSupport


class DesignAcceptanceService(DesignAcceptanceServiceInterface):
    def __init__(
        self,
        *,
        projects: ProjectStoreInterface,
        ledger: DesignLedgerInterface,
        specs: DesignSpecRepositoryInterface,
        jobs: JobRepositoryInterface,
        clock: ClockInterface,
    ) -> None:
        self._projects = projects
        self._ledger = ledger
        self._specs = specs
        self._jobs = jobs
        self._clock = clock

    async def accept(
        self,
        project_id: UUID,
        *,
        visual_choice: VisualDecision = VisualDecision.DECLINED,
        accepted_by: str | None = None,
        direct: DirectBuild | None = None,
    ) -> ProjectRecord:
        project = await self._projects.get(project_id)
        if project is None:
            raise ValueError(f"unknown project {project_id}")
        spec = await self._specs.load(project_id, project.cycle)
        if spec is None:
            raise ValueError("no synthesized design spec exists")
        events = await self._ledger.all_for_project(project_id)
        evidence = DesignSpecSupport.build_design_evidence(
            spec,
            open_blocking_questions=DesignSpecSupport.count_open_blocking_questions(events),
            accepted=True,
            visual_decision=visual_choice,
            unsettled_design_jobs=await self._jobs.count_unsettled(
                project_id, cycle=project.cycle, phase=Phase.DESIGN
            ),
        )
        state = PhaseState(project.phase, project.cycle, project.max_cycles, project.updated_at)
        target = Phase.VISUAL_DESIGN if visual_choice is VisualDecision.OPTED_IN else Phase.BUILD
        outcome = PhaseSupport.evaluate_transition(
            state, TransitionRequest(target, "design accepted", evidence)
        )
        if outcome != PhaseSupport.ALLOWED:
            raise ValueError("; ".join(outcome.violations))

        await self._specs.publish(project_id, project.cycle, spec)
        now = self._clock.now()
        await self._ledger.append(
            project_id,
            project.cycle,
            None,
            None,
            DesignAcceptanceService._choice_event(visual_choice, now, accepted_by),
        )
        accepted = await self._projects.transition(project_id, expected=Phase.DESIGN, to=target)
        if visual_choice is VisualDecision.OPTED_IN:
            await self._enqueue_visual_inventory(accepted)
        else:
            await BuildKickoff.enqueue_build_decompose(self._jobs, accepted, direct)
        return accepted

    async def _enqueue_visual_inventory(self, project: ProjectRecord) -> JobRecord:
        return await self._jobs.enqueue(
            EnqueueRequest(
                project_id=project.project_id,
                cycle=project.cycle,
                phase=Phase.VISUAL_DESIGN,
                kind="visual.inventory",
                idempotency_key=Job.idempotency_key(
                    project.project_id, project.cycle, "visual.inventory", "interactive"
                ),
                requirement={"effort": Effort.HIGH.name.lower()},
            )
        )

    @staticmethod
    def _choice_event(
        visual_choice: VisualDecision, now: datetime, accepted_by: str | None = None
    ) -> DesignEvent:
        kind = (
            EventKind.VISUAL_DESIGN_OPTED_IN
            if visual_choice is VisualDecision.OPTED_IN
            else EventKind.VISUAL_DESIGN_DECLINED
        )
        payload = {} if accepted_by is None else {"accepted_by": accepted_by}
        return DesignEvent(
            kind=kind, provenance=Provenance.TRUSTED, produced_at=now, payload=payload
        )
