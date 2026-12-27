# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable, Mapping, Sequence
from datetime import timedelta
from types import MappingProxyType
from typing import ClassVar
from uuid import UUID

from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.defer import Defer
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.cloud_client_port_interface import (
    CloudClientPortInterface,
)
from vibey.application.engine.services.interfaces.deploy_cancel_handler_interface import (
    DeployCancelHandlerInterface,
)
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.phase_ledger_interface import PhaseLedgerInterface
from vibey.application.engine.services.interfaces.project_store_interface import (
    ProjectStoreInterface,
)
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.deployment_consent import DeploymentConsent
from vibey.domain.engine.services.deployment_spec import DeploymentSpec


class DeployCancelHandler(DeployCancelHandlerInterface):
    """Abandons a deployment, releasing what vibey applied under the recorded consent.

    Releasing is a mutation: without a consent matching the spec's scope digest the job
    parks a gate instead of deciding. Only a deployment vibey applied is ever released --
    discovery lists the whole scope, which may hold resources vibey never created. The
    release asks the client to delete the deployment unit (`spec.spec_id`), as
    `deploy.route` does.
    """

    GATE_KIND: ClassVar[str] = "deploy_cancel_unreleased"
    GATE_OPTIONS: ClassVar[tuple[str, str]] = ("abandon_keep_resources", "keep_deployment")
    DEPLOYMENT_PHASES: ClassVar[frozenset[Phase]] = frozenset(
        {Phase.DEPLOY, Phase.DEPLOY_DESIGN, Phase.DEPLOY_EXECUTE, Phase.DEPLOY_REVIEW}
    )
    EXECUTE_KINDS: ClassVar[tuple[str, str]] = ("deploy.execute", "deploy.graph")
    TERMINAL_STATUSES: ClassVar[Mapping[str, str]] = MappingProxyType(
        {
            "deployment_cancelled": "cancelled",
            "deployment_cancel_withdrawn": "cancel_withdrawn",
            "deployment_cancel_refused": "refused",
        }
    )

    def __init__(
        self,
        *,
        ledgers: Mapping[Phase, PhaseLedgerInterface],
        jobs: JobRepositoryInterface,
        gates: HumanGateRepositoryInterface,
        projects: ProjectStoreInterface,
        cloud_client: CloudClientPortInterface,
        clock: ClockInterface,
        spec_provider: Callable[[UUID], DeploymentSpec | None] | None = None,
        consent_provider: Callable[[UUID], DeploymentConsent | None] | None = None,
        in_flight_retry: timedelta = timedelta(seconds=30),
    ) -> None:
        self._ledgers = ledgers
        self._jobs = jobs
        self._gates = gates
        self._projects = projects
        self._cloud = cloud_client
        self._clock = clock
        self._spec_provider = spec_provider
        self._consent_provider = consent_provider
        self._in_flight_retry = in_flight_retry

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != "deploy.cancel":
            return Failure(FailureClass.VIBEY, "expected deploy.cancel job")
        ledger = self._ledgers.get(job.phase) if isinstance(job.phase, Phase) else None
        if ledger is None:
            return Failure(FailureClass.VIBEY, f"deploy.cancel has no ledger for phase {job.phase}")

        events = await ledger.all_for_project(job.project_id)
        if (replay := self._replayed(events, job)) is not None:
            return replay
        if (running := await self._in_flight(job)) is not None:
            return Defer(
                retry_at=self._clock.now() + self._in_flight_retry,
                detail=(
                    f"deploy.cancel waits for DEPLOY_EXECUTE job {running.id} to release its lease"
                ),
            )
        gate = await self._gates.latest_for_job(job.id)
        if gate is not None:
            return await self._on_gate(job, ledger, gate)
        return await self._cancel(job, ledger, events)

    async def _cancel(
        self, job: JobRecord, ledger: PhaseLedgerInterface, events: Sequence[LedgerEvent]
    ) -> Queue.Outcome:
        spec = self._spec_provider(job.project_id) if self._spec_provider else None
        if spec is None:
            return await self._finish(
                job, ledger, False, "no deployment spec was synthesized; nothing was deployed"
            )

        discovery = await self._cloud.discover_environment(spec.target_scope)
        found = len(discovery.existing_resources)
        if not found:
            released = any(
                event.kind is EventKind.DECISION_RECORDED
                and event.job_id == job.id
                and event.payload.get("decision") == "deployment_resources_released"
                for event in events
            )
            reason = (
                "released with the recorded consent"
                if released
                else "discovery found no deployed resources"
            )
            return await self._finish(job, ledger, released, reason)
        if not await self._applied(job, events):
            return await self._finish(
                job,
                ledger,
                False,
                "no deployment was applied by vibey; resources found in the scope were not "
                "created by it",
                found=found,
            )

        consent = self._consent_provider(job.project_id) if self._consent_provider else None
        if consent is None or not consent.matches_spec(spec):
            return await self._ask(job, ledger, spec, found)

        await self._cloud.delete_resource(spec.target_scope, spec.spec_id, consent)
        await self._record(
            job,
            ledger,
            {
                "decision": "deployment_resources_released",
                "spec_id": spec.spec_id,
                "scope_digest": spec.scope_digest(),
                "existing_resources": found,
            },
        )
        return await self._finish(job, ledger, True, "released with the recorded consent")

    async def _ask(
        self, job: JobRecord, ledger: PhaseLedgerInterface, spec: DeploymentSpec, found: int
    ) -> Queue.Outcome:
        request = HumanGateRequest(
            kind=DeployCancelHandler.GATE_KIND,
            prompt=(
                "### Deployment cancel: resources remain\n\n"
                f"- **Spec**: {spec.spec_id} ({spec.target_scope.provider})\n"
                f"- **Resources found**: {found}\n"
                "- **Why vibey will not release them**: no recorded consent matches this spec's "
                "scope digest, and releasing is a mutation that needs one.\n\n"
                "Answer `abandon_keep_resources` to abandon the deployment and remove the "
                "resources yourself, or `keep_deployment` to withdraw the cancel."
            ),
            options=self.GATE_OPTIONS,
            default_answer="keep_deployment",
        )
        raised = await self._gates.raise_gate(job.project_id, job.id, request)
        await self._record(
            job,
            ledger,
            {
                "decision": "deployment_cancel_needs_decision",
                "reason": "no recorded consent matches this spec's scope digest",
                "existing_resources": found,
                "gate_id": str(raised.gate_id),
            },
        )
        return Park(request, gate=raised)

    async def _on_gate(
        self, job: JobRecord, ledger: PhaseLedgerInterface, gate: HumanGateRecord
    ) -> Queue.Outcome:
        if gate.answer is None:
            return Park(
                HumanGateRequest(
                    kind=gate.kind,
                    prompt=gate.prompt,
                    options=gate.options,
                    default_answer=gate.default_answer,
                )
            )
        choice = str(gate.answer.get("choice", "")).strip().lower()
        if choice == "abandon_keep_resources":
            return await self._finish(
                job,
                ledger,
                False,
                "consent is missing or stale; the operator chose to abandon and keep the resources",
            )
        await self._record(
            job,
            ledger,
            {
                "decision": "deployment_cancel_withdrawn",
                "reason": f"answer {choice!r}: the deployment is kept",
            },
        )
        return Success({"status": "cancel_withdrawn"})

    async def _finish(
        self,
        job: JobRecord,
        ledger: PhaseLedgerInterface,
        released: bool,
        reason: str,
        *,
        found: int | None = None,
    ) -> Queue.Outcome:
        project = await self._projects.get(job.project_id)
        if project is None:
            return Failure(FailureClass.VIBEY, f"unknown project {job.project_id}")
        if project.phase is not Phase.ABANDONED:
            if project.phase not in self.DEPLOYMENT_PHASES:
                await self._record(
                    job,
                    ledger,
                    {
                        "decision": "deployment_cancel_refused",
                        "reason": f"the project is in {project.phase}, not a deployment phase",
                    },
                )
                return Success({"status": "refused"})
            # Before the record, so a replay that finds the record finds the project abandoned.
            await self._projects.transition(
                job.project_id, expected=project.phase, to=Phase.ABANDONED
            )
        payload: dict[str, object] = {
            "decision": "deployment_cancelled",
            "released": released,
            "reason": reason,
            "next_phase": Phase.ABANDONED.name,
        }
        if found is not None:
            payload["existing_resources"] = found
        await self._record(job, ledger, payload)
        return Success({"status": "cancelled", "released": released})

    async def _in_flight(self, job: JobRecord) -> JobRecord | None:
        for kind in self.EXECUTE_KINDS:
            for record in await self._jobs.list_for_cycle(
                job.project_id, cycle=job.cycle, kind=kind
            ):
                if record.state is JobState.LEASED:
                    return record
        return None

    async def _applied(self, job: JobRecord, events: Sequence[LedgerEvent]) -> bool:
        """Whether this cycle's DEPLOY_EXECUTE may have applied anything."""
        if any(
            event.kind is EventKind.ARTIFACT_PRODUCED
            and event.payload.get("artifact_type") == "deployment_verification"
            for event in events
        ):
            return True
        stood_down = {
            event.job_id
            for event in events
            if event.kind is EventKind.DECISION_RECORDED
            and event.payload.get("decision") == "deployment_execute_skipped"
        }
        for kind in self.EXECUTE_KINDS:
            for record in await self._jobs.list_for_cycle(
                job.project_id, cycle=job.cycle, kind=kind
            ):
                if record.state is not JobState.READY and record.id not in stood_down:
                    return True
        return False

    def _replayed(self, events: Sequence[LedgerEvent], job: JobRecord) -> Queue.Outcome | None:
        """What this job answered before, so a redelivery answers the same."""
        for event in events:
            if event.kind is not EventKind.DECISION_RECORDED or event.job_id != job.id:
                continue
            status = self.TERMINAL_STATUSES.get(str(event.payload.get("decision")))
            if status is None:
                continue
            result: dict[str, object] = {"status": status, "replayed": True}
            if status == "cancelled":
                result["released"] = bool(event.payload.get("released"))
            return Success(result)
        return None

    async def _record(
        self, job: JobRecord, ledger: PhaseLedgerInterface, payload: Mapping[str, object]
    ) -> None:
        await ledger.append_event(
            project_id=job.project_id,
            cycle=job.cycle,
            job_id=job.id,
            kind=EventKind.DECISION_RECORDED,
            payload=dict(payload),
        )
