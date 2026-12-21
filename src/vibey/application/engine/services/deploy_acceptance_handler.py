# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Phase ④ DEPLOY DESIGN acceptance handler and consent guard (Milestone 10 task 10.3)."""

from collections.abc import Callable
from uuid import UUID

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.deploy_acceptance_handler_interface import (
    DeployAcceptanceHandlerInterface,
)
from vibey.application.engine.services.interfaces.deployment_consent_store_interface import (
    DeploymentConsentStoreInterface,
)
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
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


class DeployAcceptanceHandler(DeployAcceptanceHandlerInterface):
    def __init__(
        self,
        *,
        ledger: PhaseLedgerInterface,
        gates: HumanGateRepositoryInterface,
        jobs: JobRepositoryInterface,
        projects: ProjectTransitionerInterface | object,
        clock: ClockInterface,
        spec_provider: Callable[[UUID], DeploymentSpec | None] | None = None,
        consent_store: DeploymentConsentStoreInterface | None = None,
    ) -> None:
        self._ledger = ledger
        self._gates = gates
        self._jobs = jobs
        self._projects = projects
        self._clock = clock
        self._spec_provider = spec_provider
        self._consent_store = consent_store

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind not in ("deploy.spec", "deploy.accept"):
            return Failure(FailureClass.VIBEY, "expected deploy.spec or deploy.accept job")

        gate = await self._gates.latest_for_job(job.id)
        if gate is None:
            request = HumanGateRequest(
                kind="deploy_acceptance",
                prompt=(
                    "Please review the deployment specification "
                    "and grant explicit mutation consent."
                ),
                options=("accept", "reject"),
                default_answer="reject",
            )

            raised_gate = await self._gates.raise_gate(job.project_id, job.id, request)
            return Park(request, gate=raised_gate)

        if gate.answer is None:
            return Park(
                HumanGateRequest(
                    kind=gate.kind,
                    prompt=gate.prompt,
                    options=gate.options,
                    default_answer=gate.default_answer,
                )
            )

        answer_data = gate.answer
        verdict = str(answer_data.get("verdict") or answer_data.get("choice") or "reject").lower()
        explicit_consent = bool(answer_data.get("explicit_mutation_authorized", False))

        if verdict != "accept" or not explicit_consent:
            return Failure(
                FailureClass.WORK,
                "deployment specification was rejected or explicit mutation consent was denied",
            )

        spec = self._spec_provider(job.project_id) if self._spec_provider else None
        if spec is None:
            return Failure(FailureClass.VIBEY, "deployment specification not found")

        errors = spec.validate()
        if errors:
            return Failure(FailureClass.VIBEY, f"invalid deployment spec: {'; '.join(errors)}")

        digest = spec.scope_digest()
        consent = DeploymentConsent(
            consent_id=str(job.id),
            target_scope_digest=digest,
            granted_by="user",
            granted_at=self._clock.now(),
            explicit_mutation_authorized=True,
        )
        if self._consent_store is not None:
            await self._consent_store.save_consent(job.project_id, consent)

        await self._ledger.append_event(
            project_id=job.project_id,
            cycle=job.cycle,
            job_id=job.id,
            kind=EventKind.DECISION_RECORDED,
            payload={
                "decision": "deployment_spec_accepted",
                "scope_digest": digest,
                "consent_id": consent.consent_id,
            },
        )

        if hasattr(self._projects, "transition"):
            await self._projects.transition(
                job.project_id,
                expected=Phase.DEPLOY_DESIGN,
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
                requirement={"effort": Effort.LOW.name.lower()},
            )
        )

        return Success(
            {
                "verdict": "accepted",
                "scope_digest": digest,
                "next_phase": Phase.DEPLOY_EXECUTE.value,
            }
        )
