# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable, Mapping
from typing import ClassVar
from uuid import UUID

from vibey.application.engine.contracts.deployment_control_request import DeploymentControlRequest
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.models.deployment_control_refused import DeploymentControlRefused
from vibey.application.engine.services.interfaces.deployment_control_requests_interface import (
    DeploymentControlRequestsInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.ledger_reader_interface import (
    LedgerReaderInterface,
)
from vibey.application.engine.services.interfaces.project_store_interface import (
    ProjectStoreInterface,
)
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.unknown_project import UnknownProject
from vibey.domain.engine.models.wrong_phase import WrongPhase
from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.domain.engine.services.deployment_spec_codec import DeploymentSpecCodec
from vibey.domain.engine.services.interfaces.deployment_spec_codec_interface import (
    DeploymentSpecCodecInterface,
)
from vibey.domain.engine.services.job import Job


class DeploymentControlRequests(DeploymentControlRequestsInterface):
    """Decides, before anything is queued, whether a deploy plan, cancel or rollback applies,
    and enqueues exactly one job for it. The handlers write the ledger; this writes none."""

    ANY_DEPLOYMENT_PHASE: ClassVar[frozenset[Phase]] = frozenset(
        {Phase.DEPLOY_DESIGN, Phase.DEPLOY_EXECUTE, Phase.DEPLOY_REVIEW}
    )
    ROLLBACK_PHASES: ClassVar[frozenset[Phase]] = frozenset({Phase.DEPLOY_REVIEW})
    PLAN_DECISIONS: ClassVar[frozenset[str]] = frozenset(
        {"deployment_plan_evaluated", "deployment_plan_unknown"}
    )

    def __init__(
        self,
        *,
        projects: ProjectStoreInterface,
        jobs: JobRepositoryInterface,
        ledger: LedgerReaderInterface,
        spec_provider: Callable[[UUID], DeploymentSpec | None],
        codec: DeploymentSpecCodecInterface | None = None,
    ) -> None:
        self._projects = projects
        self._jobs = jobs
        self._ledger = ledger
        self._spec_provider = spec_provider
        self._codec = codec or DeploymentSpecCodec()

    async def request_plan(self, project_id: UUID) -> DeploymentControlRequest:
        project, phase = await self._admit(project_id, "plan", self.ANY_DEPLOYMENT_PHASE)
        spec = self._spec_provider(project_id)
        if spec is None:
            raise DeploymentControlRefused(
                "deploy plan needs a deployment spec; DEPLOY_DESIGN has not synthesized one"
            )
        return await self._enqueue(
            project, phase, "deploy.plan", f"plan:{self._codec.digest(spec)}", {}
        )

    async def request_cancel(self, project_id: UUID) -> DeploymentControlRequest:
        project, phase = await self._admit(project_id, "cancel", self.ANY_DEPLOYMENT_PHASE)
        return await self._enqueue(project, phase, "deploy.cancel", "cancel", {})

    async def request_rollback(self, project_id: UUID) -> DeploymentControlRequest:
        project, phase = await self._admit(project_id, "rollback", self.ROLLBACK_PHASES)
        verified = sorted(
            (
                event
                for event in await self._ledger.all_for_project(project_id)
                if event.interpretable
                and event.kind is EventKind.ARTIFACT_PRODUCED
                and event.payload.get("artifact_type") == "deployment_verification"
            ),
            key=lambda event: event.seq,
        )
        digest = verified[-1].payload.get("spec_digest") if verified else None
        if not digest:
            raise DeploymentControlRefused(
                "deploy rollback needs a verified deployment whose spec was recorded"
            )
        return await self._enqueue(
            project,
            phase,
            "deploy.rollback",
            f"rollback:{digest}",
            {"from_spec_digest": str(digest)},
        )

    async def latest_plan(self, project_id: UUID, job_id: UUID) -> Mapping[str, object] | None:
        plans = [
            event
            for event in await self._ledger.all_for_project(project_id)
            if event.kind is EventKind.DECISION_RECORDED
            and event.job_id == job_id
            and event.payload.get("decision") in self.PLAN_DECISIONS
        ]
        return max(plans, key=lambda event: event.seq).payload if plans else None

    async def _admit(
        self, project_id: UUID, verb: str, allowed: frozenset[Phase]
    ) -> tuple[ProjectRecord, Phase]:
        project = await self._projects.get(project_id)
        if project is None:
            raise UnknownProject(f"unknown project {project_id}")
        phase = project.phase
        if not isinstance(phase, Phase):
            raise WrongPhase(f"project phase {phase.value!r} is unknown; upgrade vibey")
        if phase not in allowed:
            names = [p.value for p in Phase if p in allowed]
            listed = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} or {names[-1]}"
            raise WrongPhase(f"deploy {verb} applies in {listed}; the project is in {phase.value}")
        return project, phase

    async def _enqueue(
        self,
        project: ProjectRecord,
        phase: Phase,
        kind: str,
        subject: str,
        payload: Mapping[str, object],
    ) -> DeploymentControlRequest:
        job = await self._jobs.enqueue(
            EnqueueRequest(
                project_id=project.project_id,
                cycle=project.cycle,
                phase=phase,
                kind=kind,
                idempotency_key=Job.idempotency_key(
                    project.project_id, project.cycle, kind, subject
                ),
                payload=dict(payload),
                requirement={"effort": Effort.LOW.name.lower()},
            )
        )
        return DeploymentControlRequest(job_id=job.id, kind=kind, phase=phase, subject=subject)
