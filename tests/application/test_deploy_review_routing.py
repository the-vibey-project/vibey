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
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.models.deploy_review_action import DeployReviewAction
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.deploy_review_routing_handler import (
    DeployReviewRoutingHandler,
)
from vibey.domain.engine.models.cost_boundary import CostBoundary
from vibey.domain.engine.models.identity_authority import IdentityAuthority
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.recovery_policy import RecoveryPolicy
from vibey.domain.engine.models.topology_config import TopologyConfig
from vibey.domain.engine.models.verification_contract import VerificationContract
from vibey.domain.engine.services.azure_target_scope import AzureTargetScope
from vibey.domain.engine.services.deployment_consent import DeploymentConsent
from vibey.domain.engine.services.deployment_spec import DeploymentSpec

NOW = datetime(2026, 8, 15, tzinfo=UTC)


def _reviewing(project_id: UUID) -> ProjectRecord:
    return ProjectRecord(
        project_id=project_id,
        name="p1",
        repo_path=Path("/repo"),
        phase=Phase.DEPLOY_REVIEW,
        cycle=1,
        max_cycles=5,
        config={},
        created_at=NOW,
        updated_at=NOW,
    )


async def _phase(projects: InMemoryProjectRepository, project_id: UUID) -> Phase:
    record = await projects.get(project_id)
    assert record is not None
    return record.phase


def _sample_spec() -> DeploymentSpec:
    target = AzureTargetScope("tenant-1", "sub-1", "rg-1", "dev", "eastus")
    identity = IdentityAuthority("workload_identity", "id-1", ("Contributor",))
    topology = TopologyConfig("container_app", "bicep", "Standard_B1s")
    recovery = RecoveryPolicy("revision", True)
    verification = VerificationContract("/health", ("curl /health",), 30)
    cost = CostBoundary(100.0, 10.0)
    return DeploymentSpec("spec-1", "1.0", target, identity, topology, recovery, verification, cost)


@pytest.mark.asyncio
async def test_review_routing_approve_transitions_to_done() -> None:
    ledger = LedgerViews.deploy_review(InMemoryLedgerRepository(None))
    jobs = FakeJobRepository()
    projects = InMemoryProjectRepository()
    client = FaultyCloudClient()
    spec = _sample_spec()
    consent = DeploymentConsent("c-1", spec.scope_digest(), "user", NOW, True)

    handler = DeployReviewRoutingHandler(
        ledger=ledger,
        jobs=jobs,
        projects=projects,
        azure_client=client,
        spec_provider=lambda _pid: spec,
        consent_provider=lambda _pid: consent,
    )

    base_job = make_job(uuid4())
    job = base_job.__class__(
        **{
            k: getattr(base_job, k)
            for k in base_job.__dataclass_fields__
            if k not in {"phase", "kind", "payload"}
        },
        phase=Phase.DEPLOY_REVIEW,
        kind="deploy.route",
        payload={"action": DeployReviewAction.APPROVE.value},
    )

    projects.write(_reviewing(job.project_id))
    outcome = await handler.handle(job)
    assert isinstance(outcome, Success)
    assert await _phase(projects, job.project_id) is Phase.DONE
    assert len(projects.transition_drafts) == 1


@pytest.mark.asyncio
async def test_review_routing_loop_design_transitions_to_phase4() -> None:
    ledger = LedgerViews.deploy_review(InMemoryLedgerRepository(None))
    jobs = FakeJobRepository()
    projects = InMemoryProjectRepository()
    client = FaultyCloudClient()
    spec = _sample_spec()
    consent = DeploymentConsent("c-1", spec.scope_digest(), "user", NOW, True)

    handler = DeployReviewRoutingHandler(
        ledger=ledger,
        jobs=jobs,
        projects=projects,
        azure_client=client,
        spec_provider=lambda _pid: spec,
        consent_provider=lambda _pid: consent,
    )

    base_job = make_job(uuid4())
    job = base_job.__class__(
        **{
            k: getattr(base_job, k)
            for k in base_job.__dataclass_fields__
            if k not in {"phase", "kind", "payload"}
        },
        phase=Phase.DEPLOY_REVIEW,
        kind="deploy.route",
        payload={"action": DeployReviewAction.LOOP_DESIGN.value},
    )

    projects.write(_reviewing(job.project_id))
    outcome = await handler.handle(job)
    assert isinstance(outcome, Success)
    assert await _phase(projects, job.project_id) is Phase.DEPLOY_DESIGN
    assert len(projects.transition_drafts) == 1
    enqueued = list(jobs._jobs.values())
    assert any(j.kind == "deploy.interview" for j in enqueued)


@pytest.mark.asyncio
async def test_review_routing_retry_execute_transitions_to_phase5() -> None:
    ledger = LedgerViews.deploy_review(InMemoryLedgerRepository(None))
    jobs = FakeJobRepository()
    projects = InMemoryProjectRepository()
    client = FaultyCloudClient()
    spec = _sample_spec()
    consent = DeploymentConsent("c-1", spec.scope_digest(), "user", NOW, True)

    handler = DeployReviewRoutingHandler(
        ledger=ledger,
        jobs=jobs,
        projects=projects,
        azure_client=client,
        spec_provider=lambda _pid: spec,
        consent_provider=lambda _pid: consent,
    )

    base_job = make_job(uuid4())
    job = base_job.__class__(
        **{
            k: getattr(base_job, k)
            for k in base_job.__dataclass_fields__
            if k not in {"phase", "kind", "payload"}
        },
        phase=Phase.DEPLOY_REVIEW,
        kind="deploy.route",
        payload={"action": DeployReviewAction.RETRY_EXECUTE.value},
    )

    projects.write(_reviewing(job.project_id))
    outcome = await handler.handle(job)
    assert isinstance(outcome, Success)
    assert await _phase(projects, job.project_id) is Phase.DEPLOY_EXECUTE
    assert len(projects.transition_drafts) == 1
    enqueued = list(jobs._jobs.values())
    assert any(j.kind == "deploy.execute" for j in enqueued)


@pytest.mark.asyncio
async def test_review_routing_loop_code_cleans_up_and_transitions_to_plan() -> None:
    ledger = LedgerViews.deploy_review(InMemoryLedgerRepository(None))
    jobs = FakeJobRepository()
    projects = InMemoryProjectRepository()
    client = FaultyCloudClient()
    spec = _sample_spec()
    consent = DeploymentConsent("c-1", spec.scope_digest(), "user", NOW, True)

    handler = DeployReviewRoutingHandler(
        ledger=ledger,
        jobs=jobs,
        projects=projects,
        azure_client=client,
        spec_provider=lambda _pid: spec,
        consent_provider=lambda _pid: consent,
    )

    base_job = make_job(uuid4())
    job = base_job.__class__(
        **{
            k: getattr(base_job, k)
            for k in base_job.__dataclass_fields__
            if k not in {"phase", "kind", "payload"}
        },
        phase=Phase.DEPLOY_REVIEW,
        kind="deploy.route",
        payload={"action": DeployReviewAction.LOOP_CODE_FIX.value, "cleanup_ephemeral": True},
    )

    projects.write(_reviewing(job.project_id))
    outcome = await handler.handle(job)
    assert isinstance(outcome, Success)
    assert client.deleted_resources == [spec.spec_id]
    assert await _phase(projects, job.project_id) is Phase.DESIGN
    assert len(projects.transition_drafts) == 1


@pytest.mark.asyncio
async def test_deploy_review_routing_edge_cases() -> None:
    ledger = LedgerViews.deploy_review(InMemoryLedgerRepository(None))
    jobs = FakeJobRepository()
    projects = InMemoryProjectRepository()
    client = FaultyCloudClient()
    spec = _sample_spec()
    consent = DeploymentConsent("c-1", spec.scope_digest(), "user", NOW, True)

    handler = DeployReviewRoutingHandler(
        ledger=ledger,
        jobs=jobs,
        projects=projects,
        azure_client=client,
        spec_provider=lambda _pid: spec,
        consent_provider=lambda _pid: consent,
    )

    base_job = make_job(uuid4())
    wrong_job = base_job.__class__(
        **{
            k: getattr(base_job, k)
            for k in base_job.__dataclass_fields__
            if k not in {"phase", "kind", "payload"}
        },
        phase=Phase.DEPLOY_REVIEW,
        kind="wrong.kind",
        payload={},
    )
    assert isinstance(await handler.handle(wrong_job), Failure)

    # Abort action
    abort_job = base_job.__class__(
        **{
            k: getattr(base_job, k)
            for k in base_job.__dataclass_fields__
            if k not in {"phase", "kind", "payload"}
        },
        phase=Phase.DEPLOY_REVIEW,
        kind="deploy.route",
        payload={"action": DeployReviewAction.ABORT.value},
    )
    projects.write(_reviewing(abort_job.project_id))
    outcome_abort = await handler.handle(abort_job)
    assert isinstance(outcome_abort, Success)
    assert outcome_abort.result.get("target_phase") == Phase.DONE.name


@pytest.mark.asyncio
async def test_review_routing_skips_transition_when_projects_lacks_method() -> None:
    """When projects is a plain object without a transition method,
    hasattr checks are False and the handler still succeeds."""
    ledger = LedgerViews.deploy_review(InMemoryLedgerRepository(None))
    jobs = FakeJobRepository()
    client = FaultyCloudClient()

    handler = DeployReviewRoutingHandler(
        ledger=ledger,
        jobs=jobs,
        projects=object(),
        azure_client=client,
    )

    base_job = make_job(uuid4())

    for action, expected_status in [
        (DeployReviewAction.APPROVE.value, "approved"),
        (DeployReviewAction.LOOP_DESIGN.value, "loop_design"),
        (DeployReviewAction.RETRY_EXECUTE.value, "retry_execute"),
        (DeployReviewAction.ABORT.value, DeployReviewAction.ABORT.value),
    ]:
        job = base_job.__class__(
            **{
                k: getattr(base_job, k)
                for k in base_job.__dataclass_fields__
                if k not in {"phase", "kind", "payload"}
            },
            phase=Phase.DEPLOY_REVIEW,
            kind="deploy.route",
            payload={"action": action},
        )
        outcome = await handler.handle(job)
        assert isinstance(outcome, Success)
        assert outcome.result.get("status") == expected_status
