# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Sequence
from typing import Final
from uuid import UUID

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.services.interfaces.design_acceptor_interface import (
    DesignAcceptorInterface,
)
from vibey.application.engine.services.interfaces.design_spec_repository_interface import (
    DesignSpecRepositoryInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.project_kickoff_interface import (
    ProjectKickoffInterface,
)
from vibey.application.engine.services.interfaces.project_store_interface import (
    ProjectStoreInterface,
)
from vibey.application.engine.services.interfaces.queue_priority_service_interface import (
    QueuePriorityServiceInterface,
)
from vibey.domain.engine.contracts.transition_request import TransitionRequest
from vibey.domain.engine.models.direct_build import DirectBuild
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.phase_state import PhaseState
from vibey.domain.engine.models.transition_evidence import TransitionEvidence
from vibey.domain.engine.models.unknown_project import UnknownProject
from vibey.domain.engine.models.visual_decision import VisualDecision
from vibey.domain.engine.models.wrong_phase import WrongPhase
from vibey.domain.engine.services.design_spec import DesignSpec
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.phase_support import PhaseSupport


class ProjectKickoff(ProjectKickoffInterface):
    """Starting a project's DESIGN interview, in one place.

    This used to live as a private helper inside the CLI, which was fine while
    the CLI was the only way in. It is not: the Kubernetes operator creates
    projects from a custom resource, and runbook 05 names the failure that
    follows -- a second entry point growing its own copy of the transition and
    enqueue logic, which then drifts. Both callers use this function.
    """

    @staticmethod
    async def enqueue_design_interview(
        *,
        projects: ProjectStoreInterface,
        jobs: JobRepositoryInterface,
        project_id: UUID,
        origin: str = "interactive",
        priority: QueuePriorityServiceInterface | None = None,
    ) -> UUID:
        """Move a fresh project into DESIGN and enqueue its interview.

        Idempotent through the job's idempotency key: calling it twice for the
        same project and cycle yields the same job rather than a second
        interview. That matters more for the operator than the CLI, since a
        reconcile loop will call it again every time it is unsure.

        `origin` participates in the idempotency key, so a project started from
        a custom resource and one started from the CLI are distinguishable in
        the ledger without changing behaviour.

        `priority`, when given, enqueues the interview already bumped (ADR-0054): it runs
        next, after whatever is running, through the same grant every bump passes.
        """
        project: ProjectRecord | None = await projects.get(project_id)
        if project is None:
            raise UnknownProject(f"unknown project {project_id}")
        if project.phase is Phase.INTAKE:
            project = await projects.transition(project_id, expected=Phase.INTAKE, to=Phase.DESIGN)
        if project.phase is not Phase.DESIGN:
            raise WrongPhase(f"project is in {project.phase.value}, not design")
        request = EnqueueRequest(
            project_id=project_id,
            cycle=project.cycle,
            phase=Phase.DESIGN,
            kind="design.interview",
            idempotency_key=Job.idempotency_key(
                project_id, project.cycle, "design.interview", origin
            ),
            requirement={"effort": "high"},
        )
        if priority is not None:
            job, _ = await priority.enqueue(request)
            return job.id
        return (await jobs.enqueue(request)).id

    SUPPLIED_SPEC_ACTOR: Final = "new-with-spec"

    """Who the ledger says accepted a design that was supplied rather than interviewed."""

    @staticmethod
    async def accept_supplied_design(
        *,
        projects: ProjectStoreInterface,
        specs: DesignSpecRepositoryInterface,
        acceptor: DesignAcceptorInterface,
        project_id: UUID,
        spec: DesignSpec,
        accepted_by: str = SUPPLIED_SPEC_ACTOR,
        direct: DirectBuild | None = None,
    ) -> ProjectRecord:
        """Skip DESIGN: this reviewed spec is the design, so there is nothing to interview.

        A spec an operator has already reviewed makes the DESIGN interview, its research and its
        spec synthesis work whose output is thrown away: `--accept-spec-json` on a worker could only
        act once every DESIGN job had settled, so all of it ran first (a real run spent the time and
        then hung on three research gates for evidence nobody needed). Here the project moves into
        DESIGN without an interview job, the spec is saved, and it is accepted at once through
        `DesignAcceptanceService`, whose guards still apply, with the visual-design choice declined
        as every unattended acceptance declines it. BUILD's decomposition is enqueued by the
        acceptance, as for any accepted design.

        Raises ValueError when the acceptance refuses the spec (it has no acceptance criteria, for
        one); the project and the saved spec stay, so `vibey design accept PROJECT --spec-json FILE`
        can finish it once the spec is fixed.
        """
        project: ProjectRecord | None = await projects.get(project_id)
        if project is None:
            raise UnknownProject(f"unknown project {project_id}")
        if project.phase is Phase.INTAKE:
            project = await projects.transition(project_id, expected=Phase.INTAKE, to=Phase.DESIGN)
        if project.phase is not Phase.DESIGN:
            raise WrongPhase(f"project is in {project.phase.value}, not design")
        await specs.save(project_id, project.cycle, spec)
        return await acceptor.accept(
            project_id,
            visual_choice=VisualDecision.DECLINED,
            accepted_by=accepted_by,
            direct=direct,
        )

    @staticmethod
    async def start_in_review(
        *,
        projects: ProjectStoreInterface,
        specs: DesignSpecRepositoryInterface,
        jobs: JobRepositoryInterface,
        project_id: UUID,
        spec: DesignSpec,
        run_commands: Sequence[str],
    ) -> ProjectRecord:
        """Start at REVIEW for code that already exists (ADR-0146): nothing to design or build.

        `spec` says what the code is for, so REVIEW has criteria to show and a loop back has
        something to carry. From here the ordinary REVIEW routing applies: accept finishes the
        project, requested changes reopen DESIGN, and a failing automated check reopens BUILD.
        """
        project: ProjectRecord | None = await projects.get(project_id)
        if project is None:
            raise UnknownProject(f"unknown project {project_id}")
        # Saved before the move, so a project in REVIEW always has a spec to review against.
        await specs.save(project_id, project.cycle, spec)
        if project.phase is Phase.INTAKE:
            outcome = PhaseSupport.evaluate_transition(
                PhaseState(project.phase, project.cycle, project.max_cycles, project.updated_at),
                TransitionRequest(
                    Phase.REVIEW,
                    "review of existing code",
                    TransitionEvidence(existing_code=True),
                ),
            )
            if outcome != PhaseSupport.ALLOWED:
                raise WrongPhase("; ".join(outcome.violations))
            project = await projects.transition(
                project_id,
                expected=Phase.INTAKE,
                to=Phase.REVIEW,
                guard="review of existing code",
            )
        if project.phase is not Phase.REVIEW:
            raise WrongPhase(f"project is in {project.phase.value}, not review")
        await jobs.enqueue(
            EnqueueRequest(
                project_id=project_id,
                cycle=project.cycle,
                phase=Phase.REVIEW,
                kind="review.demo",
                idempotency_key=Job.idempotency_key(
                    project_id, project.cycle, "review.demo", "entry"
                ),
                payload={"existing_code": True, "run_commands": list(run_commands)},
                requirement={"effort": "high"},
            )
        )
        return project
