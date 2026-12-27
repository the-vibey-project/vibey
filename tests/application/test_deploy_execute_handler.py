# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import dataclasses
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast
from uuid import UUID, uuid4

import pytest

from tests.application.fakes import FakeJobRepository, make_job
from tests.fakes.deploy import FaultyCloudClient
from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.system import FakeClock
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.azure_discovery_result import AzureDiscoveryResult
from vibey.application.engine.models.azure_execution_result import AzureExecutionResult
from vibey.application.engine.models.azure_resource_status import AzureResourceStatus
from vibey.application.engine.models.deploy_step import DeployStep
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.deploy_execute_handler import DeployExecuteHandler
from vibey.application.engine.services.deployment_plan_evaluator import DeploymentPlanEvaluator
from vibey.application.engine.services.deployment_plan_report import DeploymentPlanReport
from vibey.application.engine.services.interfaces.cloud_client_port_interface import (
    CloudClientPortInterface,
)
from vibey.application.engine.services.interfaces.deploy_execute_handler_interface import (
    DeployExecuteHandlerInterface,
)
from vibey.application.engine.services.interfaces.deployment_plan_evaluator_interface import (
    DeploymentPlanEvaluatorInterface,
)
from vibey.domain.engine.models.change_action import ChangeAction
from vibey.domain.engine.models.cost_boundary import CostBoundary
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.identity_authority import IdentityAuthority
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.normalized_resource_change import NormalizedResourceChange
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.recovery_policy import RecoveryPolicy
from vibey.domain.engine.models.topology_config import TopologyConfig
from vibey.domain.engine.models.verification_contract import VerificationContract
from vibey.domain.engine.services.azure_target_scope import AzureTargetScope
from vibey.domain.engine.services.deployment import Deployment
from vibey.domain.engine.services.deployment_consent import DeploymentConsent
from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.domain.engine.services.deployment_spec_codec import DeploymentSpecCodec
from vibey.domain.engine.services.job import Job
from vibey.infrastructure.engine.repositories.postgres_review_ledger import PostgresReviewLedger

NOW = datetime(2026, 8, 15, tzinfo=UTC)


async def _project_in(projects: InMemoryProjectRepository, phase: Phase) -> UUID:
    record = await projects.create("demo", Path("/repo/demo"), max_cycles=3, config={})
    await projects.transition(record.project_id, expected=Phase.INTAKE, to=phase)
    return record.project_id


async def _phase_of(projects: InMemoryProjectRepository, job: Job) -> Phase:
    record = await projects.get(job.project_id)
    assert record is not None
    return record.phase


def _sample_spec() -> DeploymentSpec:
    target = AzureTargetScope("tenant-1", "sub-1", "rg-1", "dev", "eastus")
    identity = IdentityAuthority("workload_identity", "id-1", ("Contributor",))
    topology = TopologyConfig("container_app", "bicep", "Standard_B1s")
    recovery = RecoveryPolicy("revision", True)
    verification = VerificationContract("/health", ("curl /health",), 30)
    cost = CostBoundary(100.0, 10.0)
    references = ("vault:app/db",)
    return DeploymentSpec(
        spec_id="spec-1",
        version="1.0",
        target_scope=target,
        identity=identity,
        topology=topology,
        recovery_policy=recovery,
        verification=verification,
        cost_boundary=cost,
        secret_references=references,
    )


@pytest.mark.asyncio
async def test_deploy_execute_clean_run_to_review() -> None:
    ledger = LedgerViews.deploy_execute(InMemoryLedgerRepository(None))
    jobs = FakeJobRepository()
    projects = InMemoryProjectRepository()
    project_id = await _project_in(projects, Phase.DEPLOY_EXECUTE)
    client = FaultyCloudClient()
    spec = _sample_spec()
    consent = DeploymentConsent("c-1", spec.scope_digest(), "user", NOW, True)

    handler = DeployExecuteHandler(
        ledger=ledger,
        jobs=jobs,
        projects=projects,
        azure_client=client,
        clock=FakeClock(NOW),
        spec_provider=lambda _pid: spec,
        consent_provider=lambda _pid: consent,
    )

    base_job = make_job(project_id)
    job = base_job.__class__(
        **{
            k: getattr(base_job, k)
            for k in base_job.__dataclass_fields__
            if k not in {"phase", "kind"}
        },
        phase=Phase.DEPLOY_EXECUTE,
        kind="deploy.execute",
    )

    outcome = await handler.handle(job)
    assert isinstance(outcome, Success)
    assert outcome.result.get("status") == "verified"
    assert (await _phase_of(projects, job)) is Phase.DEPLOY_REVIEW
    # Enqueued deploy.demo for Phase 6
    enqueued = list(jobs._jobs.values())
    assert any(j.kind == "deploy.demo" for j in enqueued)


@pytest.mark.asyncio
async def test_deploy_execute_failure_pauses_to_review_triage() -> None:
    ledger = LedgerViews.deploy_execute(InMemoryLedgerRepository(None))
    jobs = FakeJobRepository()
    projects = InMemoryProjectRepository()
    project_id = await _project_in(projects, Phase.DEPLOY_EXECUTE)
    client = FaultyCloudClient(fail_at=DeployStep.APPLY, failure=RuntimeError("policy_denial"))
    spec = _sample_spec()
    consent = DeploymentConsent("c-1", spec.scope_digest(), "user", NOW, True)

    handler = DeployExecuteHandler(
        ledger=ledger,
        jobs=jobs,
        projects=projects,
        azure_client=client,
        clock=FakeClock(NOW),
        spec_provider=lambda _pid: spec,
        consent_provider=lambda _pid: consent,
    )

    base_job = make_job(project_id)
    job = base_job.__class__(
        **{
            k: getattr(base_job, k)
            for k in base_job.__dataclass_fields__
            if k not in {"phase", "kind"}
        },
        phase=Phase.DEPLOY_EXECUTE,
        kind="deploy.execute",
    )

    outcome = await handler.handle(job)
    assert isinstance(outcome, Failure)
    # Transition to DEPLOY_REVIEW for triage
    assert (await _phase_of(projects, job)) is Phase.DEPLOY_REVIEW
    enqueued = list(jobs._jobs.values())
    assert any(j.kind == "deploy.triage" for j in enqueued)


@pytest.mark.asyncio
async def test_deploy_execute_edge_cases() -> None:
    ledger = LedgerViews.deploy_execute(InMemoryLedgerRepository(None))
    jobs = FakeJobRepository()
    projects = InMemoryProjectRepository()
    project_id = await _project_in(projects, Phase.DEPLOY_EXECUTE)
    client = FaultyCloudClient()
    spec = _sample_spec()
    consent = DeploymentConsent("c-1", spec.scope_digest(), "user", NOW, True)

    # Wrong job kind
    handler = DeployExecuteHandler(
        ledger=ledger,
        jobs=jobs,
        projects=projects,
        azure_client=client,
        clock=FakeClock(NOW),
        spec_provider=lambda _pid: spec,
        consent_provider=lambda _pid: consent,
    )
    base_job = make_job(project_id)
    wrong_job = base_job.__class__(
        **{
            k: getattr(base_job, k)
            for k in base_job.__dataclass_fields__
            if k not in {"phase", "kind"}
        },
        phase=Phase.DEPLOY_EXECUTE,
        kind="other.kind",
    )
    assert isinstance(await handler.handle(wrong_job), Failure)

    # Missing spec
    handler_no_spec = DeployExecuteHandler(
        ledger=ledger,
        jobs=jobs,
        projects=projects,
        azure_client=client,
        clock=FakeClock(NOW),
        spec_provider=lambda _pid: None,
        consent_provider=lambda _pid: consent,
    )
    job = base_job.__class__(
        **{
            k: getattr(base_job, k)
            for k in base_job.__dataclass_fields__
            if k not in {"phase", "kind"}
        },
        phase=Phase.DEPLOY_EXECUTE,
        kind="deploy.execute",
    )
    assert isinstance(await handler_no_spec.handle(job), Failure)

    # Missing consent
    handler_no_consent = DeployExecuteHandler(
        ledger=ledger,
        jobs=jobs,
        projects=projects,
        azure_client=client,
        clock=FakeClock(NOW),
        spec_provider=lambda _pid: spec,
        consent_provider=lambda _pid: None,
    )
    assert isinstance(await handler_no_consent.handle(job), Failure)

    # Verification failure
    client_verify_fail = FaultyCloudClient(degrade_at_verify=True)
    handler_verify_fail = DeployExecuteHandler(
        ledger=ledger,
        jobs=jobs,
        projects=projects,
        azure_client=client_verify_fail,
        clock=FakeClock(NOW),
        spec_provider=lambda _pid: spec,
        consent_provider=lambda _pid: consent,
    )
    outcome_vf = await handler_verify_fail.handle(job)
    assert isinstance(outcome_vf, Failure)


@pytest.mark.asyncio
async def test_deploy_execute_skips_transition_without_transition_method() -> None:
    """Success path with projects=object() covers hasattr False at line 107."""
    ledger = LedgerViews.deploy_execute(InMemoryLedgerRepository(None))
    jobs = FakeJobRepository()
    client = FaultyCloudClient()
    spec = _sample_spec()
    consent = DeploymentConsent("c-1", spec.scope_digest(), "user", NOW, True)

    handler = DeployExecuteHandler(
        ledger=ledger,
        jobs=jobs,
        projects=object(),
        azure_client=client,
        clock=FakeClock(NOW),
        spec_provider=lambda _pid: spec,
        consent_provider=lambda _pid: consent,
    )

    base_job = make_job(uuid4())
    job = base_job.__class__(
        **{
            k: getattr(base_job, k)
            for k in base_job.__dataclass_fields__
            if k not in {"phase", "kind"}
        },
        phase=Phase.DEPLOY_EXECUTE,
        kind="deploy.execute",
    )

    outcome = await handler.handle(job)
    assert isinstance(outcome, Success)
    assert outcome.result.get("status") == "verified"
    enqueued = list(jobs._jobs.values())
    assert any(j.kind == "deploy.demo" for j in enqueued)


@pytest.mark.asyncio
async def test_deploy_execute_failure_skips_transition_without_transition_method() -> None:
    """Failure path with projects=object() covers hasattr False at line 150."""
    ledger = LedgerViews.deploy_execute(InMemoryLedgerRepository(None))
    jobs = FakeJobRepository()
    client = FaultyCloudClient(fail_at=DeployStep.APPLY, failure=RuntimeError("policy_denial"))
    spec = _sample_spec()
    consent = DeploymentConsent("c-1", spec.scope_digest(), "user", NOW, True)

    handler = DeployExecuteHandler(
        ledger=ledger,
        jobs=jobs,
        projects=object(),
        azure_client=client,
        clock=FakeClock(NOW),
        spec_provider=lambda _pid: spec,
        consent_provider=lambda _pid: consent,
    )

    base_job = make_job(uuid4())
    job = base_job.__class__(
        **{
            k: getattr(base_job, k)
            for k in base_job.__dataclass_fields__
            if k not in {"phase", "kind"}
        },
        phase=Phase.DEPLOY_EXECUTE,
        kind="deploy.execute",
    )

    outcome = await handler.handle(job)
    assert isinstance(outcome, Failure)
    enqueued = list(jobs._jobs.values())
    assert any(j.kind == "deploy.triage" for j in enqueued)


class InMemoryCannotPreview:
    """The cloud port without the preview verb."""

    def __init__(self) -> None:
        self._inner = FaultyCloudClient()

    async def discover_environment(self, scope: AzureTargetScope) -> AzureDiscoveryResult:
        return await self._inner.discover_environment(scope)

    async def execute_plan(
        self, spec: DeploymentSpec, consent: DeploymentConsent
    ) -> AzureExecutionResult:
        raise AssertionError("an unknown plan must never be applied")

    async def get_resource_status(
        self, scope: AzureTargetScope, resource_id: str
    ) -> AzureResourceStatus:
        return await self._inner.get_resource_status(scope, resource_id)

    async def delete_resource(
        self, scope: AzureTargetScope, resource_id: str, consent: DeploymentConsent
    ) -> None:
        raise AssertionError("an unknown plan must never delete")


class _FixedReportEvaluator:
    def __init__(self, report: DeploymentPlanReport) -> None:
        self._report = report

    async def evaluate(
        self, spec: DeploymentSpec, client: CloudClientPortInterface
    ) -> DeploymentPlanReport:
        await client.discover_environment(spec.target_scope)
        return self._report


class _CancelDuringPlanEvaluator:
    def __init__(self, jobs: FakeJobRepository, project_id: UUID) -> None:
        self._jobs = jobs
        self._project_id = project_id

    async def evaluate(
        self, spec: DeploymentSpec, client: CloudClientPortInterface
    ) -> DeploymentPlanReport:
        await _request_cancel(self._jobs, self._project_id)
        return await DeploymentPlanEvaluator().evaluate(spec, client)


class _UnreadableLedger:
    """Proves the early return: with no cancel job, nothing reads the whole ledger."""

    def __init__(self, inner: PostgresReviewLedger) -> None:
        self._inner = inner

    async def append_event(self, **kwargs: Any) -> None:
        await self._inner.append_event(**kwargs)

    async def all_for_project(self, project_id: UUID) -> Sequence[LedgerEvent]:
        raise AssertionError("the ledger was read with no cancel to check")


async def _request_cancel(jobs: FakeJobRepository, project_id: UUID) -> JobRecord:
    return await jobs.enqueue(
        EnqueueRequest(
            project_id=project_id,
            cycle=1,
            phase=Phase.DEPLOY_EXECUTE,
            kind="deploy.cancel",
            idempotency_key="cancel-1",
            requirement={},
        )
    )


class _Deploy:
    """One handler over fresh fakes, with its consented job ready to run."""

    def __init__(
        self,
        projects: InMemoryProjectRepository,
        project_id: UUID,
        *,
        client: CloudClientPortInterface | None = None,
        evaluator: DeploymentPlanEvaluatorInterface | None = None,
        jobs: FakeJobRepository | None = None,
        unreadable_ledger: bool = False,
    ) -> None:
        self.repo = InMemoryLedgerRepository(None)
        self.ledger = LedgerViews.deploy_execute(self.repo)
        self.jobs = jobs or FakeJobRepository()
        self.client = client or FaultyCloudClient()
        self.spec = _sample_spec()
        consent = DeploymentConsent("c-1", self.spec.scope_digest(), "user", NOW, True)
        self.handler = DeployExecuteHandler(
            ledger=_UnreadableLedger(self.ledger) if unreadable_ledger else self.ledger,
            jobs=self.jobs,
            projects=projects,
            azure_client=self.client,
            clock=FakeClock(NOW),
            spec_provider=lambda _pid: self.spec,
            consent_provider=lambda _pid: consent,
            evaluator=evaluator,
        )
        base = make_job(project_id)
        self.job = dataclasses.replace(base, phase=Phase.DEPLOY_EXECUTE, kind="deploy.execute")

    async def events(self) -> Sequence[LedgerEvent]:
        return await self.ledger.all_for_project(self.job.project_id)

    async def decisions(self) -> list[object]:
        return [
            e.payload.get("decision")
            for e in await self.events()
            if e.kind is EventKind.DECISION_RECORDED
        ]

    def queued(self, kind: str) -> list[JobRecord]:
        return [j for j in self.jobs._jobs.values() if j.kind == kind]


async def _deploying() -> tuple[InMemoryProjectRepository, UUID]:
    projects = InMemoryProjectRepository()
    return projects, await _project_in(projects, Phase.DEPLOY_EXECUTE)


def _report(spec: DeploymentSpec, *changes: NormalizedResourceChange) -> DeploymentPlanReport:
    return DeploymentPlanReport(
        spec_id=spec.spec_id,
        scope_digest=spec.scope_digest(),
        provider="azure",
        existing_resources=0,
        previewed=True,
        evaluation=Deployment.evaluate_iac_plan(changes, spec.cost_boundary),
        reason="",
    )


@pytest.mark.asyncio
async def test_a_requested_cancel_skips_everything() -> None:
    projects, project_id = await _deploying()
    jobs = FakeJobRepository()
    cancel = await _request_cancel(jobs, project_id)
    deploy = _Deploy(projects, project_id, jobs=jobs)

    outcome = await deploy.handler.handle(deploy.job)

    assert isinstance(outcome, Success)
    assert outcome.result == {"status": "cancelled", "cancel_job_id": str(cancel.id)}
    assert isinstance(deploy.client, FaultyCloudClient)
    assert deploy.client.steps_run == []
    (skipped,) = await deploy.events()
    assert skipped.payload["decision"] == "deployment_execute_skipped"
    assert skipped.payload["cancel_job_id"] == str(cancel.id)
    assert (await _phase_of(projects, deploy.job)) is Phase.DEPLOY_EXECUTE
    assert [j.kind for j in deploy.jobs._jobs.values()] == ["deploy.cancel"]


@pytest.mark.asyncio
async def test_a_withdrawn_cancel_does_not_block() -> None:
    projects, project_id = await _deploying()
    jobs = FakeJobRepository()
    cancel = await _request_cancel(jobs, project_id)
    deploy = _Deploy(projects, project_id, jobs=jobs)
    await deploy.ledger.append_event(
        project_id=project_id,
        cycle=1,
        job_id=cancel.id,
        kind=EventKind.DECISION_RECORDED,
        payload={"decision": "deployment_cancel_withdrawn"},
    )

    outcome = await deploy.handler.handle(deploy.job)

    assert isinstance(outcome, Success)
    assert outcome.result["status"] == "verified"


@pytest.mark.asyncio
@pytest.mark.parametrize("state", [JobState.FAILED, JobState.CANCELLED])
async def test_a_finished_unsuccessful_cancel_does_not_block(state: JobState) -> None:
    projects, project_id = await _deploying()
    jobs = FakeJobRepository()
    cancel = await _request_cancel(jobs, project_id)
    jobs._jobs[cancel.id] = dataclasses.replace(cancel, state=state)
    deploy = _Deploy(projects, project_id, jobs=jobs)

    outcome = await deploy.handler.handle(deploy.job)

    assert isinstance(outcome, Success)
    assert outcome.result["status"] == "verified"


@pytest.mark.asyncio
async def test_no_cancel_means_no_ledger_read() -> None:
    projects, project_id = await _deploying()
    deploy = _Deploy(projects, project_id, unreadable_ledger=True)

    assert isinstance(await deploy.handler.handle(deploy.job), Success)


@pytest.mark.asyncio
async def test_a_cancel_requested_during_the_plan_stops_the_apply() -> None:
    projects, project_id = await _deploying()
    jobs = FakeJobRepository()
    deploy = _Deploy(
        projects, project_id, jobs=jobs, evaluator=_CancelDuringPlanEvaluator(jobs, project_id)
    )

    outcome = await deploy.handler.handle(deploy.job)

    assert isinstance(outcome, Success)
    assert outcome.result["status"] == "cancelled"
    assert isinstance(deploy.client, FaultyCloudClient)
    assert DeployStep.APPLY not in deploy.client.steps_run


@pytest.mark.asyncio
async def test_a_safe_plan_is_recorded_then_applied() -> None:
    projects, project_id = await _deploying()
    deploy = _Deploy(projects, project_id, evaluator=DeploymentPlanEvaluator())

    outcome = await deploy.handler.handle(deploy.job)

    assert isinstance(outcome, Success)
    assert isinstance(deploy.client, FaultyCloudClient)
    assert deploy.client.steps_run == [
        DeployStep.DISCOVER,
        DeployStep.PLAN,
        DeployStep.APPLY,
        DeployStep.VERIFY,
    ]
    events = await deploy.events()
    assert events[0].payload["decision"] == "deployment_plan_evaluated"
    assert events[-1].payload["artifact_type"] == "deployment_verification"


@pytest.mark.asyncio
async def test_an_unknown_plan_goes_to_triage() -> None:
    projects, project_id = await _deploying()
    deploy = _Deploy(
        projects,
        project_id,
        client=InMemoryCannotPreview(),
        evaluator=DeploymentPlanEvaluator(),
    )

    outcome = await deploy.handler.handle(deploy.job)

    assert isinstance(outcome, Failure)
    assert outcome.failure_class is FailureClass.WORK
    events = await deploy.events()
    assert events[0].payload["decision"] == "deployment_plan_unknown"
    (finding,) = [e for e in events if e.kind is EventKind.FINDING_RAISED]
    assert finding.payload["failure_class"] == "ambiguous_configuration"
    assert not [e for e in events if e.kind is EventKind.ARTIFACT_PRODUCED]
    assert len(deploy.queued("deploy.triage")) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("change", "failure_class"),
    [
        (
            NormalizedResourceChange("db", "database", ChangeAction.DELETE, 0.0),
            "destructive_data_migration",
        ),
        (NormalizedResourceChange("app", "app", ChangeAction.CREATE, 500.0), "cap_exhausted"),
    ],
)
async def test_an_unsafe_plan_goes_to_triage_with_its_class(
    change: NormalizedResourceChange, failure_class: str
) -> None:
    projects, project_id = await _deploying()
    deploy = _Deploy(
        projects,
        project_id,
        evaluator=_FixedReportEvaluator(_report(_sample_spec(), change)),
    )

    outcome = await deploy.handler.handle(deploy.job)

    assert isinstance(outcome, Failure)
    (finding,) = [e for e in await deploy.events() if e.kind is EventKind.FINDING_RAISED]
    assert finding.payload["failure_class"] == failure_class
    assert isinstance(deploy.client, FaultyCloudClient)
    assert DeployStep.APPLY not in deploy.client.steps_run


@pytest.mark.asyncio
async def test_a_failure_outside_the_plan_stays_a_policy_denial() -> None:
    projects, project_id = await _deploying()
    deploy = _Deploy(
        projects,
        project_id,
        client=FaultyCloudClient(fail_at=DeployStep.APPLY, failure=RuntimeError("denied")),
    )

    await deploy.handler.handle(deploy.job)

    (finding,) = [e for e in await deploy.events() if e.kind is EventKind.FINDING_RAISED]
    assert finding.payload["failure_class"] == "policy_denial"


@pytest.mark.asyncio
async def test_the_verification_artifact_carries_the_spec() -> None:
    projects, project_id = await _deploying()
    deploy = _Deploy(projects, project_id)

    await deploy.handler.handle(deploy.job)

    (artifact,) = [e for e in await deploy.events() if e.kind is EventKind.ARTIFACT_PRODUCED]
    codec = DeploymentSpecCodec()
    assert artifact.payload["spec"] == codec.to_payload(deploy.spec)
    assert artifact.payload["spec_digest"] == codec.digest(deploy.spec)
    assert artifact.payload["spec_id"] == deploy.spec.spec_id
    assert artifact.payload["scope_digest"] == deploy.spec.scope_digest()
    # Read back through the ledger's redaction, the spec is still the one that was verified.
    restored = codec.from_payload(cast("dict[str, object]", artifact.payload["spec"]))
    assert restored == deploy.spec
    assert codec.digest(restored) == artifact.payload["spec_digest"]


@pytest.mark.asyncio
async def test_without_an_evaluator_the_graph_is_as_before() -> None:
    projects, project_id = await _deploying()
    deploy = _Deploy(projects, project_id)

    await deploy.handler.handle(deploy.job)

    assert isinstance(deploy.client, FaultyCloudClient)
    assert deploy.client.steps_run == [DeployStep.DISCOVER, DeployStep.APPLY, DeployStep.VERIFY]
    assert "deployment_plan_evaluated" not in await deploy.decisions()


def test_the_handler_satisfies_its_interface() -> None:
    handler = DeployExecuteHandler(
        ledger=LedgerViews.deploy_execute(InMemoryLedgerRepository(None)),
        jobs=FakeJobRepository(),
        projects=object(),
        azure_client=FaultyCloudClient(),
        clock=FakeClock(NOW),
    )
    assert isinstance(handler, DeployExecuteHandlerInterface)
