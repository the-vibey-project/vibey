# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable, Mapping, Sequence
from typing import ClassVar
from uuid import UUID

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.cloud_client_port_interface import (
    CloudClientPortInterface,
)
from vibey.application.engine.services.interfaces.deploy_rollback_handler_interface import (
    DeployRollbackHandlerInterface,
)
from vibey.application.engine.services.interfaces.deployment_spec_store_interface import (
    DeploymentSpecStoreInterface,
)
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.phase_ledger_interface import PhaseLedgerInterface
from vibey.domain.engine.contracts.invalid_deployment_payload import InvalidDeploymentPayload
from vibey.domain.engine.models.deployment_failure_class import DeploymentFailureClass
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.deployment_consent import DeploymentConsent
from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.domain.engine.services.deployment_spec_codec import DeploymentSpecCodec
from vibey.domain.engine.services.interfaces.deployment_spec_codec_interface import (
    DeploymentSpecCodecInterface,
)
from vibey.domain.engine.services.job import Job


class DeployRollbackHandler(DeployRollbackHandlerInterface):
    """Re-applies the last earlier verified deployment state (the clients' apply is
    create-or-update, so re-applying is the rollback). Two cases are a person's to decide and
    park a gate: there is no earlier state, or the recorded consent does not cover it. The
    phase never changes."""

    NO_TARGET_GATE_KIND: ClassVar[str] = "deploy_rollback_no_target"
    NO_TARGET_OPTIONS: ClassVar[tuple[str, str]] = ("cancel_deployment", "keep_current")
    NEEDS_CONSENT_GATE_KIND: ClassVar[str] = "deploy_rollback_needs_consent"
    NEEDS_CONSENT_OPTIONS: ClassVar[tuple[str, str]] = ("loop_deploy_design", "keep_current")

    def __init__(
        self,
        *,
        ledger: PhaseLedgerInterface,
        jobs: JobRepositoryInterface,
        gates: HumanGateRepositoryInterface,
        cloud_client: CloudClientPortInterface,
        spec_store: DeploymentSpecStoreInterface,
        consent_provider: Callable[[UUID], DeploymentConsent | None] | None = None,
        codec: DeploymentSpecCodecInterface | None = None,
    ) -> None:
        self._ledger = ledger
        self._jobs = jobs
        self._gates = gates
        self._cloud = cloud_client
        self._spec_store = spec_store
        self._consent_provider = consent_provider
        self._codec = codec or DeploymentSpecCodec()

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != "deploy.rollback":
            return Failure(FailureClass.VIBEY, "expected deploy.rollback job")
        if job.phase != Phase.DEPLOY_REVIEW:
            return Failure(FailureClass.VIBEY, "deploy.rollback must run in DEPLOY_REVIEW")

        events = await self._ledger.all_for_project(job.project_id)
        if (replay := await self._replayed(events, job)) is not None:
            return replay
        gate = await self._gates.latest_for_job(job.id)
        if gate is not None:
            return await self._on_gate(job, gate)
        return await self._roll_back(job, events)

    async def _roll_back(self, job: JobRecord, events: Sequence[LedgerEvent]) -> Queue.Outcome:
        verified = sorted(
            (
                event
                for event in events
                if event.interpretable
                and event.kind is EventKind.ARTIFACT_PRODUCED
                and event.payload.get("artifact_type") == "deployment_verification"
            ),
            key=lambda event: event.seq,
        )
        if not verified:
            return await self._refuse(job, "no verified deployment is recorded")
        current_digest = str(verified[-1].payload.get("spec_digest", ""))
        requested = str(job.payload.get("from_spec_digest", ""))
        if current_digest != requested:
            return await self._refuse(
                job,
                "the deployed state changed since the rollback was requested "
                f"({requested} -> {current_digest})",
            )
        target, unreadable = self._target(verified[:-1], current_digest)
        if target is None:
            request = HumanGateRequest(
                kind=DeployRollbackHandler.NO_TARGET_GATE_KIND,
                options=self.NO_TARGET_OPTIONS,
                default_answer="keep_current",
                prompt=(
                    "### Deployment rollback: no earlier state\n\n"
                    "No earlier verified deployment state is recorded to return to "
                    f"({unreadable} earlier verification(s) carry no readable spec).\n\n"
                    "Answer `cancel_deployment` to cancel and release this deployment, or "
                    "`keep_current` to keep it."
                ),
            )
            return await self._ask(job, request, "no earlier verified deployment state")
        consent = self._consent_provider(job.project_id) if self._consent_provider else None
        if consent is None or not consent.matches_spec(target):
            request = HumanGateRequest(
                kind=DeployRollbackHandler.NEEDS_CONSENT_GATE_KIND,
                options=self.NEEDS_CONSENT_OPTIONS,
                default_answer="keep_current",
                prompt=(
                    "### Deployment rollback: consent does not cover the earlier state\n\n"
                    f"The earlier verified spec {target.spec_id} targets scope digest "
                    f"{target.scope_digest()}, which the recorded consent does not authorize."
                    "\n\nAnswer `loop_deploy_design` to return to deployment design and consent "
                    "again, or `keep_current` to keep the current deployment."
                ),
            )
            return await self._ask(
                job, request, "the recorded consent does not cover the earlier spec"
            )
        return await self._apply(job, target, consent, current_digest)

    def _target(
        self, earlier: Sequence[LedgerEvent], current_digest: str
    ) -> tuple[DeploymentSpec | None, int]:
        unreadable = 0
        for event in reversed(earlier):
            payload = event.payload.get("spec")
            if not isinstance(payload, Mapping):
                unreadable += 1
                continue
            if str(event.payload.get("spec_digest", "")) == current_digest:
                continue
            try:
                return self._codec.from_payload(payload), unreadable
            except InvalidDeploymentPayload:
                unreadable += 1
        return None, unreadable

    async def _apply(
        self,
        job: JobRecord,
        target: DeploymentSpec,
        consent: DeploymentConsent,
        current_digest: str,
    ) -> Queue.Outcome:
        try:
            result = await self._cloud.execute_plan(target, consent)
            status = await self._cloud.get_resource_status(target.target_scope, target.spec_id)
            if status.provisioning_state != "Succeeded" or status.health_state != "Healthy":
                raise RuntimeError(
                    "rollback verification failed: "
                    f"{status.provisioning_state}/{status.health_state}"
                )
        except Exception as error:
            await self._ledger.append_event(
                project_id=job.project_id,
                cycle=job.cycle,
                job_id=job.id,
                kind=EventKind.FINDING_RAISED,
                payload={
                    "finding_id": f"rollback-{job.id}",
                    "failure_class": DeploymentFailureClass.RECOVERY_OUTSIDE_RUNBOOK.value,
                    "error": str(error),
                },
            )
            return Failure(FailureClass.WORK, str(error))

        await self._spec_store.save_spec(job.project_id, target)
        to_digest = self._codec.digest(target)
        await self._ledger.append_event(
            project_id=job.project_id,
            cycle=job.cycle,
            job_id=job.id,
            kind=EventKind.ARTIFACT_PRODUCED,
            payload={
                "artifact_type": "deployment_verification",
                "deployment_id": result.deployment_id,
                "outputs": dict(result.outputs),
                "spec_id": target.spec_id,
                "scope_digest": target.scope_digest(),
                "spec": self._codec.to_payload(target),
                "spec_digest": to_digest,
                "rolled_back_from": current_digest,
            },
        )
        await self._record_rolled_back(job, current_digest, to_digest, target.spec_id)
        return Success({"status": "rolled_back", "to_spec_digest": to_digest})

    async def _record_rolled_back(
        self, job: JobRecord, from_digest: str, to_digest: str, spec_id: str
    ) -> None:
        await self._record(
            job,
            {
                "decision": "deployment_rolled_back",
                "from_spec_digest": from_digest,
                "to_spec_digest": to_digest,
                "spec_id": spec_id,
            },
        )

    async def _replayed(
        self, events: Sequence[LedgerEvent], job: JobRecord
    ) -> Queue.Outcome | None:
        """What this job already did, so a redelivery answers the same and does nothing new."""
        own = [event for event in events if event.interpretable and event.job_id == job.id]
        for event in own:
            if event.kind is not EventKind.DECISION_RECORDED:
                continue
            match event.payload.get("decision"):
                case "deployment_rolled_back":
                    digest = event.payload.get("to_spec_digest")
                    return Success(
                        {"status": "rolled_back", "to_spec_digest": digest, "replayed": True}
                    )
                case "deployment_rollback_withdrawn":
                    choice = event.payload.get("choice")
                    return Success(
                        {"status": "rollback_withdrawn", "choice": choice, "replayed": True}
                    )
                case "deployment_rollback_refused":
                    return Success({"status": "refused", "replayed": True})
        for event in own:
            # A crash between the two appends: the artifact is there, the decision is not.
            if (
                event.kind is EventKind.ARTIFACT_PRODUCED
                and event.payload.get("artifact_type") == "deployment_verification"
            ):
                to_digest = str(event.payload.get("spec_digest", ""))
                await self._record_rolled_back(
                    job,
                    str(event.payload.get("rolled_back_from", "")),
                    to_digest,
                    str(event.payload.get("spec_id", "")),
                )
                return Success(
                    {"status": "rolled_back", "to_spec_digest": to_digest, "replayed": True}
                )
        return None

    async def _ask(self, job: JobRecord, request: HumanGateRequest, reason: str) -> Queue.Outcome:
        raised = await self._gates.raise_gate(job.project_id, job.id, request)
        await self._record(
            job,
            {
                "decision": "deployment_rollback_needs_decision",
                "reason": reason,
                "gate_id": str(raised.gate_id),
            },
        )
        return Park(request, gate=raised)

    async def _on_gate(self, job: JobRecord, gate: HumanGateRecord) -> Queue.Outcome:
        if gate.answer is None:
            return Park(
                HumanGateRequest(
                    kind=gate.kind,
                    prompt=gate.prompt,
                    options=gate.options,
                    default_answer=gate.default_answer,
                )
            )
        answered = gate.answer.get("choice", gate.answer.get("verdict", ""))
        choice = str(answered).strip().lower()
        if gate.kind == self.NO_TARGET_GATE_KIND and choice == "cancel_deployment":
            await self._enqueue(job, "deploy.cancel", {})
        elif gate.kind == self.NEEDS_CONSENT_GATE_KIND and choice == "loop_deploy_design":
            await self._enqueue(job, "deploy.route", {"action": "loop_deploy_design"})
        await self._record(
            job,
            {
                "decision": "deployment_rollback_withdrawn",
                "reason": f"gate {gate.kind} answered {choice!r}",
                "choice": choice,
            },
        )
        return Success({"status": "rollback_withdrawn", "choice": choice})

    async def _enqueue(self, job: JobRecord, kind: str, payload: Mapping[str, object]) -> None:
        await self._jobs.enqueue(
            EnqueueRequest(
                project_id=job.project_id,
                cycle=job.cycle,
                phase=Phase.DEPLOY_REVIEW,
                kind=kind,
                idempotency_key=Job.idempotency_key(
                    job.project_id, job.cycle, kind, f"rollback:{job.id}"
                ),
                payload=dict(payload),
                requirement={"effort": Effort.LOW.name.lower()},
            )
        )

    async def _refuse(self, job: JobRecord, reason: str) -> Queue.Outcome:
        await self._record(job, {"decision": "deployment_rollback_refused", "reason": reason})
        return Success({"status": "refused"})

    async def _record(self, job: JobRecord, payload: Mapping[str, object]) -> None:
        await self._ledger.append_event(
            project_id=job.project_id,
            cycle=job.cycle,
            job_id=job.id,
            kind=EventKind.DECISION_RECORDED,
            payload=dict(payload),
        )
