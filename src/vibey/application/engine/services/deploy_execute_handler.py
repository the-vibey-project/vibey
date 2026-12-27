# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable
from uuid import UUID

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.models.unsafe_deployment_plan import UnsafeDeploymentPlan
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.cloud_client_port_interface import (
    CloudClientPortInterface,
)
from vibey.application.engine.services.interfaces.deploy_execute_handler_interface import (
    DeployExecuteHandlerInterface,
)
from vibey.application.engine.services.interfaces.deployment_plan_evaluator_interface import (
    DeploymentPlanEvaluatorInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.phase_ledger_interface import PhaseLedgerInterface
from vibey.application.engine.services.interfaces.project_transitioner_interface import (
    ProjectTransitionerInterface,
)
from vibey.domain.engine.models.deployment_failure_class import DeploymentFailureClass
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.deployment_consent import DeploymentConsent
from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.domain.engine.services.deployment_spec_codec import DeploymentSpecCodec
from vibey.domain.engine.services.interfaces.deployment_spec_codec_interface import (
    DeploymentSpecCodecInterface,
)
from vibey.domain.engine.services.job import Job


class DeployExecuteHandler(DeployExecuteHandlerInterface):
    """Orchestrates Phase ⑤ execution graph:
    discover -> plan -> validate -> apply -> configure -> migrate -> release -> verify.
    """

    def __init__(
        self,
        *,
        ledger: PhaseLedgerInterface,
        jobs: JobRepositoryInterface,
        projects: ProjectTransitionerInterface | object,
        azure_client: CloudClientPortInterface,
        clock: ClockInterface,
        spec_provider: Callable[[UUID], DeploymentSpec | None] | None = None,
        consent_provider: Callable[[UUID], DeploymentConsent | None] | None = None,
        evaluator: DeploymentPlanEvaluatorInterface | None = None,
        codec: DeploymentSpecCodecInterface | None = None,
    ) -> None:
        self._ledger = ledger
        self._jobs = jobs
        self._projects = projects
        self._azure = azure_client
        self._clock = clock
        self._spec_provider = spec_provider
        self._consent_provider = consent_provider
        self._evaluator = evaluator
        self._codec = codec or DeploymentSpecCodec()

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind not in ("deploy.execute", "deploy.graph"):
            return Failure(FailureClass.VIBEY, "expected deploy.execute or deploy.graph job")

        # A cancel outranks the spec and consent lookups: nothing below may run for it.
        if (cancel := await self._cancel_request(job)) is not None:
            return await self._skip_for_cancel(job, cancel)

        spec = self._spec_provider(job.project_id) if self._spec_provider else None
        if spec is None:
            return Failure(FailureClass.VIBEY, "deployment specification missing")

        consent = self._consent_provider(job.project_id) if self._consent_provider else None
        if consent is None or not consent.matches_spec(spec):
            return Failure(FailureClass.WORK, "valid deployment mutation consent is missing")

        try:
            # 1. Discover, 2. Plan & 3. Validate (ADR-0013 what-if): the evaluator
            # discovers itself, so an evaluated deploy discovers once.
            if self._evaluator is None:
                await self._azure.discover_environment(spec.target_scope)
            else:
                await self._plan(job, spec, self._evaluator)

            # Planning is slow, so a cancel may have arrived since the first look.
            if (cancel := await self._cancel_request(job)) is not None:
                return await self._skip_for_cancel(job, cancel)

            # 4. Apply
            exec_result = await self._azure.execute_plan(spec, consent)

            # 5. Configure & 6. Migrate & 7. Release
            # (Progressive traffic exposure / revision update)

            # 8. Verify
            status = await self._azure.get_resource_status(spec.target_scope, spec.spec_id)
            if status.provisioning_state != "Succeeded" or status.health_state != "Healthy":
                raise RuntimeError(
                    f"Resource health check failed: "
                    f"{status.provisioning_state}/{status.health_state}"
                )

            # Success: Record evidence and transition to Phase 6 Review
            await self._ledger.append_event(
                project_id=job.project_id,
                cycle=job.cycle,
                job_id=job.id,
                kind=EventKind.ARTIFACT_PRODUCED,
                payload={
                    "artifact_type": "deployment_verification",
                    "deployment_id": exec_result.deployment_id,
                    "outputs": exec_result.outputs,
                    # What a rollback re-applies (secret references only, never values).
                    "spec_id": spec.spec_id,
                    "scope_digest": spec.scope_digest(),
                    "spec": self._codec.to_payload(spec),
                    "spec_digest": self._codec.digest(spec),
                },
            )

            if hasattr(self._projects, "transition"):
                await self._projects.transition(
                    job.project_id,
                    expected=Phase.DEPLOY_EXECUTE,
                    to=Phase.DEPLOY_REVIEW,
                )

            await self._jobs.enqueue(
                EnqueueRequest(
                    project_id=job.project_id,
                    cycle=job.cycle,
                    phase=Phase.DEPLOY_REVIEW,
                    kind="deploy.demo",
                    idempotency_key=Job.idempotency_key(
                        job.project_id, job.cycle, "deploy.demo", str(job.id)
                    ),
                    requirement={"effort": Effort.HIGH.name.lower()},
                )
            )

            return Success(
                {
                    "status": "verified",
                    "deployment_id": exec_result.deployment_id,
                    "outputs": exec_result.outputs,
                }
            )

        except Exception as e:
            # Pause and transition to DEPLOY_REVIEW for triage
            err_msg = str(e)
            failure_class = (
                e.failure_class
                if isinstance(e, UnsafeDeploymentPlan)
                else DeploymentFailureClass.POLICY_DENIAL
            )
            await self._ledger.append_event(
                project_id=job.project_id,
                cycle=job.cycle,
                job_id=job.id,
                kind=EventKind.FINDING_RAISED,
                payload={
                    "finding_id": f"finding-{job.id}",
                    "failure_class": failure_class.value,
                    "error": err_msg,
                },
            )

            if hasattr(self._projects, "transition"):
                await self._projects.transition(
                    job.project_id,
                    expected=Phase.DEPLOY_EXECUTE,
                    to=Phase.DEPLOY_REVIEW,
                )

            await self._jobs.enqueue(
                EnqueueRequest(
                    project_id=job.project_id,
                    cycle=job.cycle,
                    phase=Phase.DEPLOY_REVIEW,
                    kind="deploy.triage",
                    idempotency_key=Job.idempotency_key(
                        job.project_id, job.cycle, "deploy.triage", str(job.id)
                    ),
                    payload={"error": err_msg},
                    requirement={"effort": Effort.HIGH.name.lower()},
                )
            )

            return Failure(FailureClass.WORK, err_msg)

    async def _plan(
        self,
        job: JobRecord,
        spec: DeploymentSpec,
        evaluator: DeploymentPlanEvaluatorInterface,
    ) -> None:
        """Record the plan, then refuse to apply an unsafe or unknown one."""
        report = await evaluator.evaluate(spec, self._azure)
        await self._ledger.append_event(
            project_id=job.project_id,
            cycle=job.cycle,
            job_id=job.id,
            kind=EventKind.DECISION_RECORDED,
            payload=report.to_payload(),
        )
        blocking = report.blocking_class()
        if blocking is not None:
            raise UnsafeDeploymentPlan(report.summary(), failure_class=blocking)

    async def _cancel_request(self, job: JobRecord) -> JobRecord | None:
        """The oldest `deploy.cancel` job of this cycle that still stands, or None."""
        cancels = [
            cancel
            for cancel in await self._jobs.list_for_cycle(
                job.project_id, cycle=job.cycle, kind="deploy.cancel"
            )
            if cancel.state not in (JobState.FAILED, JobState.CANCELLED)
        ]
        if not cancels:
            return None
        withdrawn = {
            event.job_id
            for event in await self._ledger.all_for_project(job.project_id)
            if event.kind is EventKind.DECISION_RECORDED
            and event.payload.get("decision") == "deployment_cancel_withdrawn"
        }
        return next((cancel for cancel in cancels if cancel.id not in withdrawn), None)

    async def _skip_for_cancel(self, job: JobRecord, cancel: JobRecord) -> Queue.Outcome:
        await self._ledger.append_event(
            project_id=job.project_id,
            cycle=job.cycle,
            job_id=job.id,
            kind=EventKind.DECISION_RECORDED,
            payload={
                "decision": "deployment_execute_skipped",
                "reason": "a deploy.cancel job was requested for this cycle",
                "cancel_job_id": str(cancel.id),
            },
        )
        return Success({"status": "cancelled", "cancel_job_id": str(cancel.id)})
