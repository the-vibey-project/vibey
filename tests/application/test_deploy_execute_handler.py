# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from tests.application.fakes import FakeJobRepository, make_job
from tests.fakes.deploy import FaultyCloudClient
from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.system import FakeClock
from vibey.application.engine.models.deploy_step import DeployStep
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.deploy_execute_handler import DeployExecuteHandler
from vibey.domain.engine.models.cost_boundary import CostBoundary
from vibey.domain.engine.models.identity_authority import IdentityAuthority
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.recovery_policy import RecoveryPolicy
from vibey.domain.engine.models.topology_config import TopologyConfig
from vibey.domain.engine.models.verification_contract import VerificationContract
from vibey.domain.engine.services.azure_target_scope import AzureTargetScope
from vibey.domain.engine.services.deployment_consent import DeploymentConsent
from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.domain.engine.services.job import Job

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
    return DeploymentSpec(
        spec_id="spec-1",
        version="1.0",
        target_scope=target,
        identity=identity,
        topology=topology,
        recovery_policy=recovery,
        verification=verification,
        cost_boundary=cost,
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
