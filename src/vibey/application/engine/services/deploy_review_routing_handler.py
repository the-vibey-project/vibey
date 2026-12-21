# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable
from uuid import UUID

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.deploy_review_action import DeployReviewAction
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.cloud_client_port_interface import (
    CloudClientPortInterface,
)
from vibey.application.engine.services.interfaces.deploy_review_routing_handler_interface import (
    DeployReviewRoutingHandlerInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.phase_ledger_interface import PhaseLedgerInterface
from vibey.application.engine.services.interfaces.project_transitioner_interface import (
    ProjectTransitionerInterface,
)
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.deployment_consent import DeploymentConsent
from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.domain.engine.services.job import Job


class DeployReviewRoutingHandler(DeployReviewRoutingHandlerInterface):
    """Routes Phase ⑥ review outcomes to DONE, DEPLOY_DESIGN, DEPLOY_EXECUTE, or PLAN."""

    def __init__(
        self,
        *,
        ledger: PhaseLedgerInterface,
        jobs: JobRepositoryInterface,
        projects: ProjectTransitionerInterface | object,
        azure_client: CloudClientPortInterface,
        spec_provider: Callable[[UUID], DeploymentSpec | None] | None = None,
        consent_provider: Callable[[UUID], DeploymentConsent | None] | None = None,
    ) -> None:
        self._ledger = ledger
        self._jobs = jobs
        self._projects = projects
        self._azure = azure_client
        self._spec_provider = spec_provider
        self._consent_provider = consent_provider

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != "deploy.route":
            return Failure(FailureClass.VIBEY, "expected deploy.route job")

        payload = job.payload or {}
        raw_action = str(payload.get("action", "approve")).lower()

        spec = self._spec_provider(job.project_id) if self._spec_provider else None
        consent = self._consent_provider(job.project_id) if self._consent_provider else None

        if raw_action in (DeployReviewAction.APPROVE.value, "approve", "done"):
            await self._ledger.append_event(
                project_id=job.project_id,
                cycle=job.cycle,
                job_id=job.id,
                kind=EventKind.DECISION_RECORDED,
                payload={"decision": "deployment_approved", "next_phase": Phase.DONE.name},
            )
            if hasattr(self._projects, "transition"):
                await self._projects.transition(
                    job.project_id,
                    expected=Phase.DEPLOY_REVIEW,
                    to=Phase.DONE,
                )
            return Success({"status": "approved", "target_phase": Phase.DONE.name})

        if raw_action in (
            DeployReviewAction.LOOP_DESIGN.value,
            "loop_deploy_design",
            "loop_design",
            "request_changes",
        ):
            await self._ledger.append_event(
                project_id=job.project_id,
                cycle=job.cycle,
                job_id=job.id,
                kind=EventKind.DECISION_RECORDED,
                payload={"decision": "loop_deploy_design", "next_phase": Phase.DEPLOY_DESIGN.name},
            )
            if hasattr(self._projects, "transition"):
                await self._projects.transition(
                    job.project_id,
                    expected=Phase.DEPLOY_REVIEW,
                    to=Phase.DEPLOY_DESIGN,
                )
            await self._jobs.enqueue(
                EnqueueRequest(
                    project_id=job.project_id,
                    cycle=job.cycle,
                    phase=Phase.DEPLOY_DESIGN,
                    kind="deploy.interview",
                    idempotency_key=Job.idempotency_key(
                        job.project_id, job.cycle, "deploy.interview", str(job.id)
                    ),
                    requirement={"effort": Effort.HIGH.name.lower()},
                )
            )
            return Success({"status": "loop_design", "target_phase": Phase.DEPLOY_DESIGN.name})

        if raw_action in (
            DeployReviewAction.RETRY_EXECUTE.value,
            "retry_deploy_execute",
            "retry_execute",
        ):
            await self._ledger.append_event(
                project_id=job.project_id,
                cycle=job.cycle,
                job_id=job.id,
                kind=EventKind.DECISION_RECORDED,
                payload={
                    "decision": "retry_deploy_execute",
                    "next_phase": Phase.DEPLOY_EXECUTE.name,
                },
            )
            if hasattr(self._projects, "transition"):
                await self._projects.transition(
                    job.project_id,
                    expected=Phase.DEPLOY_REVIEW,
                    to=Phase.DEPLOY_EXECUTE,
                )
            await self._jobs.enqueue(
                EnqueueRequest(
                    project_id=job.project_id,
                    cycle=job.cycle,
                    phase=Phase.DEPLOY_EXECUTE,
                    kind="deploy.execute",
                    idempotency_key=Job.idempotency_key(
                        job.project_id, job.cycle, "deploy.execute", str(job.id)
                    ),
                    requirement={"effort": Effort.HIGH.name.lower()},
                )
            )
            return Success({"status": "retry_execute", "target_phase": Phase.DEPLOY_EXECUTE.name})

        # LOOP_CODE_FIX or ABORT
        if payload.get("cleanup_ephemeral") and spec is not None and consent is not None:
            await self._azure.delete_resource(spec.target_scope, spec.spec_id, consent)

        target_phase = (
            Phase.DESIGN if raw_action == DeployReviewAction.LOOP_CODE_FIX.value else Phase.DONE
        )

        await self._ledger.append_event(
            project_id=job.project_id,
            cycle=job.cycle,
            job_id=job.id,
            kind=EventKind.DECISION_RECORDED,
            payload={"decision": raw_action, "next_phase": target_phase.name},
        )
        if hasattr(self._projects, "transition"):
            await self._projects.transition(
                job.project_id,
                expected=Phase.DEPLOY_REVIEW,
                to=target_phase,
            )

        return Success({"status": raw_action, "target_phase": target_phase.name})
