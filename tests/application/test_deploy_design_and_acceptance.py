# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from tests.application.fakes import (
    FakeHumanGateRepository,
    FakeJobRepository,
    make_job,
)
from tests.fakes.deploy import InMemoryDeploymentStateStore
from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.system import FakeClock
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.deploy_acceptance_handler import DeployAcceptanceHandler
from vibey.application.engine.services.deploy_design_handler import DeployDesignHandler
from vibey.application.engine.services.deploy_interview_handler import DeployInterviewHandler
from vibey.application.engine.services.deploy_synthesize_handler import DeploySynthesizeHandler
from vibey.domain.engine.models.cost_boundary import CostBoundary
from vibey.domain.engine.models.deploy_config import DeployConfig
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.identity_authority import IdentityAuthority
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.recovery_policy import RecoveryPolicy
from vibey.domain.engine.models.topology_config import TopologyConfig
from vibey.domain.engine.models.verification_contract import VerificationContract
from vibey.domain.engine.services.azure_target_scope import AzureTargetScope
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


def _valid_spec() -> DeploymentSpec:
    target = AzureTargetScope(
        tenant_id="tenant-123",
        subscription_id="sub-456",
        resource_group="rg-vibey-dev",
        environment="dev",
        region="eastus",
    )
    identity = IdentityAuthority(
        identity_type="workload_identity_oidc",
        principal_id="principal-789",
        approved_roles=("Contributor",),
    )
    topology = TopologyConfig(
        service_type="container_app",
        iac_provider="bicep",
        sku="Standard_B1s",
    )
    recovery = RecoveryPolicy(
        progressive_exposure="revision",
        auto_rollback_on_health_failure=True,
    )
    verification = VerificationContract(
        health_endpoint="/health",
        smoke_tests=("curl -f https://example.com/health",),
        bake_window_seconds=60,
    )
    cost = CostBoundary(
        max_monthly_budget_usd=100.0,
        max_deployment_cost_usd=10.0,
    )
    return DeploymentSpec(
        spec_id="spec-dep-1",
        version="1.0.0",
        target_scope=target,
        identity=identity,
        topology=topology,
        recovery_policy=recovery,
        verification=verification,
        cost_boundary=cost,
        secret_references=(
            "@Microsoft.KeyVault(SecretUri=https://kv.vault.azure.net/secrets/db/)",
        ),
    )


@pytest.mark.asyncio
async def test_deploy_interview_handler_flow() -> None:
    ledger = LedgerViews.deploy_design(InMemoryLedgerRepository(None))
    gates = FakeHumanGateRepository()
    clock = FakeClock(NOW)

    handler = DeployInterviewHandler(ledger=ledger, gates=gates, clock=clock)
    base_job = make_job(uuid4())
    job = base_job.__class__(
        **{
            k: getattr(base_job, k)
            for k in base_job.__dataclass_fields__
            if k not in {"phase", "kind"}
        },
        phase=Phase.DEPLOY_DESIGN,
        kind="deploy.interview",
    )

    # Initial pass raises human gate for interview stage
    outcome = await handler.handle(job)
    assert isinstance(outcome, Park)

    # Answering the gate appends answer to ledger and completes step
    gate = await gates.latest_for_job(job.id)
    assert gate is not None
    await gates.answer(
        gate.gate_id,
        answer={"stage": 1, "target": "container_app", "environment": "dev"},
        answered_by="user",
    )

    outcome2 = await handler.handle(job)
    assert isinstance(outcome2, Success)
    assert any(
        e.kind == EventKind.ANSWER_GIVEN for e in await ledger.all_for_project(job.project_id)
    )


@pytest.mark.asyncio
async def test_deploy_synthesize_handler() -> None:
    ledger = LedgerViews.deploy_design(InMemoryLedgerRepository(None))
    clock = FakeClock(NOW)

    handler = DeploySynthesizeHandler(ledger=ledger, clock=clock)
    base_job = make_job(uuid4())
    job = base_job.__class__(
        **{
            k: getattr(base_job, k)
            for k in base_job.__dataclass_fields__
            if k not in {"phase", "kind"}
        },
        phase=Phase.DEPLOY_DESIGN,
        kind="deploy.synthesize",
    )

    outcome = await handler.handle(job)
    assert isinstance(outcome, Success)
    assert outcome.result.get("status") == "synthesized"
    assert any(
        e.kind == EventKind.ARTIFACT_PRODUCED for e in await ledger.all_for_project(job.project_id)
    )


@pytest.mark.asyncio
async def test_deploy_acceptance_handler_success() -> None:
    ledger = LedgerViews.deploy_design(InMemoryLedgerRepository(None))
    gates = FakeHumanGateRepository()
    jobs = FakeJobRepository()
    projects = InMemoryProjectRepository()
    project_id = await _project_in(projects, Phase.DEPLOY_DESIGN)
    clock = FakeClock(NOW)

    spec = _valid_spec()
    handler = DeployAcceptanceHandler(
        ledger=ledger,
        gates=gates,
        jobs=jobs,
        projects=projects,
        clock=clock,
        spec_provider=lambda _pid: spec,
    )
    base_job = make_job(project_id)
    job = base_job.__class__(
        **{
            k: getattr(base_job, k)
            for k in base_job.__dataclass_fields__
            if k not in {"phase", "kind"}
        },
        phase=Phase.DEPLOY_DESIGN,
        kind="deploy.spec",
    )

    # Initial pass raises acceptance gate
    outcome = await handler.handle(job)
    assert isinstance(outcome, Park)

    # User accepts deployment specification & grants mutation consent
    gate = await gates.latest_for_job(job.id)
    assert gate is not None
    await gates.answer(
        gate.gate_id,
        answer={"verdict": "accept", "explicit_mutation_authorized": True},
        answered_by="user",
    )

    outcome2 = await handler.handle(job)
    assert isinstance(outcome2, Success)
    assert outcome2.result.get("verdict") == "accepted"
    assert (await _phase_of(projects, job)) is Phase.DEPLOY_EXECUTE
    assert len(jobs._jobs) == 1
    enqueued_job = next(iter(jobs._jobs.values()))
    assert enqueued_job.kind == "deploy.execute"


@pytest.mark.asyncio
async def test_deploy_acceptance_handler_rejections() -> None:
    ledger = LedgerViews.deploy_design(InMemoryLedgerRepository(None))
    gates = FakeHumanGateRepository()
    jobs = FakeJobRepository()
    projects = InMemoryProjectRepository()
    project_id = await _project_in(projects, Phase.DEPLOY_DESIGN)
    clock = FakeClock(NOW)

    handler = DeployAcceptanceHandler(
        ledger=ledger,
        gates=gates,
        jobs=jobs,
        projects=projects,
        clock=clock,
        spec_provider=lambda _pid: None,
    )
    base_job = make_job(project_id)
    job = base_job.__class__(
        **{
            k: getattr(base_job, k)
            for k in base_job.__dataclass_fields__
            if k not in {"phase", "kind"}
        },
        phase=Phase.DEPLOY_DESIGN,
        kind="deploy.spec",
    )

    await handler.handle(job)
    gate = await gates.latest_for_job(job.id)
    assert gate is not None

    # Reject verdict
    await gates.answer(gate.gate_id, answer={"verdict": "reject"}, answered_by="user")
    outcome_reject = await handler.handle(job)
    assert isinstance(outcome_reject, Failure)

    # Missing spec with accept verdict. A gate is answered once, so this answers a second.
    regate = await gates.raise_gate(
        job.project_id,
        job.id,
        HumanGateRequest(kind=gate.kind, prompt=gate.prompt, options=gate.options),
    )
    await gates.answer(
        regate.gate_id,
        answer={"verdict": "accept", "explicit_mutation_authorized": True},
        answered_by="user",
    )
    outcome_no_spec = await handler.handle(job)
    assert isinstance(outcome_no_spec, Failure)


@pytest.mark.asyncio
async def test_deploy_handlers_edge_cases() -> None:
    ledger = LedgerViews.deploy_design(InMemoryLedgerRepository(None))
    gates = FakeHumanGateRepository()
    jobs = FakeJobRepository()
    projects = InMemoryProjectRepository()
    project_id = await _project_in(projects, Phase.DEPLOY_DESIGN)
    clock = FakeClock(NOW)

    # Wrong kinds
    interview_handler = DeployInterviewHandler(ledger=ledger, gates=gates, clock=clock)
    synthesize_handler = DeploySynthesizeHandler(ledger=ledger, clock=clock)
    invalid_spec = DeploymentSpec(
        spec_id="",
        version="",
        target_scope=AzureTargetScope("", "", "", "", ""),
        identity=IdentityAuthority("", "", ()),
        topology=TopologyConfig("", "", ""),
        recovery_policy=RecoveryPolicy("", False),
        verification=VerificationContract("", (), -1),
        cost_boundary=CostBoundary(-1, -1),
    )
    acceptance_handler = DeployAcceptanceHandler(
        ledger=ledger,
        gates=gates,
        jobs=jobs,
        projects=projects,
        clock=clock,
        spec_provider=lambda _pid: invalid_spec,
    )

    base_job = make_job(project_id)
    wrong_job = base_job.__class__(
        **{
            k: getattr(base_job, k)
            for k in base_job.__dataclass_fields__
            if k not in {"phase", "kind"}
        },
        phase=Phase.DEPLOY_DESIGN,
        kind="other.kind",
    )

    assert isinstance(await interview_handler.handle(wrong_job), Failure)
    assert isinstance(await synthesize_handler.handle(wrong_job), Failure)
    assert isinstance(await acceptance_handler.handle(wrong_job), Failure)


@pytest.mark.asyncio
async def test_deploy_acceptance_skips_transition_without_transition_method() -> None:
    """When projects is a plain object without transition, the handler still succeeds."""
    ledger = LedgerViews.deploy_design(InMemoryLedgerRepository(None))
    gates = FakeHumanGateRepository()
    jobs = FakeJobRepository()
    clock = FakeClock(NOW)

    spec = _valid_spec()
    handler = DeployAcceptanceHandler(
        ledger=ledger,
        gates=gates,
        jobs=jobs,
        projects=object(),
        clock=clock,
        spec_provider=lambda _pid: spec,
    )
    base_job = make_job(uuid4())
    job = base_job.__class__(
        **{
            k: getattr(base_job, k)
            for k in base_job.__dataclass_fields__
            if k not in {"phase", "kind"}
        },
        phase=Phase.DEPLOY_DESIGN,
        kind="deploy.spec",
    )

    outcome = await handler.handle(job)
    assert isinstance(outcome, Park)

    gate = await gates.latest_for_job(job.id)
    assert gate is not None
    await gates.answer(
        gate.gate_id,
        answer={"verdict": "accept", "explicit_mutation_authorized": True},
        answered_by="user",
    )

    outcome2 = await handler.handle(job)
    assert isinstance(outcome2, Success)
    assert outcome2.result.get("verdict") == "accepted"
    assert len(jobs._jobs) >= 1


@pytest.mark.asyncio
async def test_deploy_interview_reparks_when_gate_unanswered() -> None:
    """Covers deploy_design_handler.py line 45: gate.answer is None re-parks."""
    ledger = LedgerViews.deploy_design(InMemoryLedgerRepository(None))
    gates = FakeHumanGateRepository()
    clock = FakeClock(NOW)

    handler = DeployInterviewHandler(ledger=ledger, gates=gates, clock=clock)
    base_job = make_job(uuid4())
    job = base_job.__class__(
        **{
            k: getattr(base_job, k)
            for k in base_job.__dataclass_fields__
            if k not in {"phase", "kind"}
        },
        phase=Phase.DEPLOY_DESIGN,
        kind="deploy.interview",
    )

    outcome1 = await handler.handle(job)
    assert isinstance(outcome1, Park)
    outcome2 = await handler.handle(job)
    assert isinstance(outcome2, Park)


@pytest.mark.asyncio
async def test_deploy_acceptance_reparks_when_gate_unanswered() -> None:
    """Covers deploy_acceptance_handler.py line 58: gate.answer is None re-parks."""
    ledger = LedgerViews.deploy_design(InMemoryLedgerRepository(None))
    gates = FakeHumanGateRepository()
    jobs = FakeJobRepository()
    projects = InMemoryProjectRepository()
    project_id = await _project_in(projects, Phase.DEPLOY_DESIGN)
    clock = FakeClock(NOW)

    handler = DeployAcceptanceHandler(
        ledger=ledger,
        gates=gates,
        jobs=jobs,
        projects=projects,
        clock=clock,
        spec_provider=lambda _pid: _valid_spec(),
    )
    base_job = make_job(project_id)
    job = base_job.__class__(
        **{
            k: getattr(base_job, k)
            for k in base_job.__dataclass_fields__
            if k not in {"phase", "kind"}
        },
        phase=Phase.DEPLOY_DESIGN,
        kind="deploy.spec",
    )

    outcome1 = await handler.handle(job)
    assert isinstance(outcome1, Park)
    outcome2 = await handler.handle(job)
    assert isinstance(outcome2, Park)


@pytest.mark.asyncio
async def test_deploy_acceptance_invalid_spec_returns_failure() -> None:
    """Covers deploy_acceptance_handler.py line 83: invalid spec validation."""
    ledger = LedgerViews.deploy_design(InMemoryLedgerRepository(None))
    gates = FakeHumanGateRepository()
    jobs = FakeJobRepository()
    projects = InMemoryProjectRepository()
    project_id = await _project_in(projects, Phase.DEPLOY_DESIGN)
    clock = FakeClock(NOW)

    invalid_spec = DeploymentSpec(
        spec_id="",
        version="",
        target_scope=AzureTargetScope("", "", "", "", ""),
        identity=IdentityAuthority("", "", ()),
        topology=TopologyConfig("", "", ""),
        recovery_policy=RecoveryPolicy("", False),
        verification=VerificationContract("", (), -1),
        cost_boundary=CostBoundary(-1, -1),
    )
    handler = DeployAcceptanceHandler(
        ledger=ledger,
        gates=gates,
        jobs=jobs,
        projects=projects,
        clock=clock,
        spec_provider=lambda _pid: invalid_spec,
    )
    base_job = make_job(project_id)
    job = base_job.__class__(
        **{
            k: getattr(base_job, k)
            for k in base_job.__dataclass_fields__
            if k not in {"phase", "kind"}
        },
        phase=Phase.DEPLOY_DESIGN,
        kind="deploy.spec",
    )

    await handler.handle(job)
    gate = await gates.latest_for_job(job.id)
    assert gate is not None
    await gates.answer(
        gate.gate_id,
        answer={"verdict": "accept", "explicit_mutation_authorized": True},
        answered_by="user",
    )
    outcome = await handler.handle(job)
    assert isinstance(outcome, Failure)


@pytest.mark.asyncio
async def test_deploy_interview_with_jobs_enqueues_synthesize() -> None:
    from dataclasses import replace

    from tests.application.fakes import FakeJobRepository

    ledger = LedgerViews.deploy_design(InMemoryLedgerRepository(None))
    gates = FakeHumanGateRepository()
    jobs = FakeJobRepository()
    handler = DeployInterviewHandler(ledger=ledger, gates=gates, clock=FakeClock(NOW), jobs=jobs)
    job = replace(make_job(uuid4()), phase=Phase.DEPLOY_DESIGN, kind="deploy.interview")

    first = await handler.handle(job)
    assert isinstance(first, Park)
    gate = await gates.latest_for_job(job.id)
    assert gate is not None
    await gates.answer(gate.gate_id, answer={"choice": "accept_defaults"}, answered_by="user")

    outcome = await handler.handle(job)

    assert isinstance(outcome, Success)
    synth = [j for j in jobs._jobs.values() if j.kind == "deploy.synthesize"]
    assert len(synth) == 1
    assert synth[0].phase is Phase.DEPLOY_DESIGN


@pytest.mark.asyncio
async def test_deploy_synthesize_with_jobs_enqueues_spec() -> None:
    from dataclasses import replace

    from tests.application.fakes import FakeJobRepository

    jobs = FakeJobRepository()
    handler = DeploySynthesizeHandler(
        ledger=LedgerViews.deploy_design(InMemoryLedgerRepository(None)),
        clock=FakeClock(NOW),
        jobs=jobs,
    )
    job = replace(make_job(uuid4()), phase=Phase.DEPLOY_DESIGN, kind="deploy.synthesize")

    outcome = await handler.handle(job)

    assert isinstance(outcome, Success)
    spec_jobs = [j for j in jobs._jobs.values() if j.kind == "deploy.spec"]
    assert len(spec_jobs) == 1
    assert spec_jobs[0].phase is Phase.DEPLOY_DESIGN


@pytest.mark.asyncio
async def test_synthesize_builds_and_persists_a_valid_spec_from_answers() -> None:
    from dataclasses import replace

    interview_answer = {"environment": "prod", "region": "westeurope", "sku": "dedicated"}
    job = replace(make_job(uuid4()), phase=Phase.DEPLOY_DESIGN, kind="deploy.synthesize")
    ledger = LedgerViews.deploy_design(InMemoryLedgerRepository(None))
    payload = {"stage": "deploy_elicitation", "answer": interview_answer}
    await ledger.append_event(job.project_id, 1, uuid4(), EventKind.ANSWER_GIVEN, payload)
    store = InMemoryDeploymentStateStore()
    handler = DeploySynthesizeHandler(
        ledger=ledger, clock=FakeClock(NOW), jobs=None, spec_store=store
    )

    outcome = await handler.handle(job)

    assert isinstance(outcome, Success)
    assert len(store.saved_specs) == 1
    spec = store.saved_specs[0]
    assert spec.target_scope.environment == "prod"
    assert spec.target_scope.region == "westeurope"
    assert spec.topology.sku == "dedicated"
    assert spec.validate() == []


@pytest.mark.asyncio
async def test_synthesize_rejects_answers_that_produce_an_invalid_spec() -> None:
    from dataclasses import replace

    bad_answer = {"tenant_id": "   "}
    job = replace(make_job(uuid4()), phase=Phase.DEPLOY_DESIGN, kind="deploy.synthesize")
    ledger = LedgerViews.deploy_design(InMemoryLedgerRepository(None))
    payload = {"stage": "deploy_elicitation", "answer": bad_answer}
    await ledger.append_event(job.project_id, 1, uuid4(), EventKind.ANSWER_GIVEN, payload)
    store = InMemoryDeploymentStateStore()
    handler = DeploySynthesizeHandler(ledger=ledger, clock=FakeClock(NOW), spec_store=store)

    outcome = await handler.handle(job)

    assert isinstance(outcome, Failure)
    assert "invalid" in outcome.detail
    assert store.saved_specs == []


@pytest.mark.asyncio
async def test_acceptance_persists_the_consent_it_grants() -> None:
    from dataclasses import replace

    from tests.application.fakes import FakeJobRepository

    gates = FakeHumanGateRepository()
    consent_store = InMemoryDeploymentStateStore()
    spec = _valid_spec()
    handler = DeployAcceptanceHandler(
        ledger=LedgerViews.deploy_design(InMemoryLedgerRepository(None)),
        gates=gates,
        jobs=FakeJobRepository(),
        projects=object(),
        clock=FakeClock(NOW),
        spec_provider=lambda _pid: spec,
        consent_store=consent_store,
    )
    job = replace(make_job(uuid4()), phase=Phase.DEPLOY_DESIGN, kind="deploy.accept")

    first = await handler.handle(job)
    assert not isinstance(first, Success)
    gate = await gates.latest_for_job(job.id)
    assert gate is not None
    await gates.answer(
        gate.gate_id,
        answer={"verdict": "accept", "explicit_mutation_authorized": True},
        answered_by="user",
    )

    outcome = await handler.handle(job)

    assert isinstance(outcome, Success)
    assert len(consent_store.saved_consents) == 1
    consent = consent_store.saved_consents[0]
    assert consent.target_scope_digest == spec.scope_digest()
    assert consent.matches_spec(spec) is True


@pytest.mark.asyncio
async def test_synthesize_skips_foreign_stages_and_non_mapping_answers() -> None:
    from dataclasses import replace

    job = replace(make_job(uuid4()), phase=Phase.DEPLOY_DESIGN, kind="deploy.synthesize")
    ledger = LedgerViews.deploy_design(InMemoryLedgerRepository(None))
    for payload in (
        {"stage": "design_interview", "answer": {"unrelated": "x"}},
        {"stage": "deploy_elicitation", "answer": "accept_defaults"},
    ):
        await ledger.append_event(job.project_id, 1, uuid4(), EventKind.ANSWER_GIVEN, payload)
    store = InMemoryDeploymentStateStore()
    handler = DeploySynthesizeHandler(ledger=ledger, clock=FakeClock(NOW), spec_store=store)

    outcome = await handler.handle(job)

    assert isinstance(outcome, Success)
    assert len(store.saved_specs) == 1
    # neither event contributed answers, so the defaults stand
    assert store.saved_specs[0].target_scope.environment == "dev"


def test_the_default_spec_is_sovereign_and_valid() -> None:
    spec = DeployDesignHandler.build_deployment_spec(project_id=uuid4(), cycle=1, answers={})

    assert spec.target_scope.provider == "openstack"
    assert spec.target_scope.region == "RegionOne"
    assert spec.topology.iac_provider == "heat"
    assert spec.validate() == []


def test_the_spec_follows_an_azure_target() -> None:
    spec = DeployDesignHandler.build_deployment_spec(
        project_id=uuid4(), cycle=1, answers={}, deploy=DeployConfig(target="azure", iac="bicep")
    )

    scope = spec.target_scope
    assert (scope.provider, scope.region, spec.topology.iac_provider) == (
        "azure",
        "eastus",
        "bicep",
    )
    assert spec.validate() == []


def test_answers_cannot_switch_the_cloud() -> None:
    spec = DeployDesignHandler.build_deployment_spec(
        project_id=uuid4(),
        cycle=1,
        answers={"provider": "azure", "region": "westeurope", "iac_provider": "heat"},
    )

    assert spec.target_scope.provider == "openstack"
    assert spec.target_scope.region == "westeurope"
    assert spec.topology.iac_provider == "heat"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("deploy", "expected"),
    [
        (DeployConfig(target="azure", iac="bicep"), ("azure", "eastus", "bicep")),
        (None, ("openstack", "RegionOne", "heat")),
    ],
)
async def test_the_synthesize_handler_stamps_the_configured_target(
    deploy: DeployConfig | None, expected: tuple[str, str, str]
) -> None:
    store = InMemoryDeploymentStateStore()
    handler = DeploySynthesizeHandler(
        ledger=LedgerViews.deploy_design(InMemoryLedgerRepository(None)),
        clock=FakeClock(NOW),
        spec_store=store,
        deploy=deploy,
    )
    job = replace(make_job(uuid4()), phase=Phase.DEPLOY_DESIGN, kind="deploy.synthesize")

    assert isinstance(await handler.handle(job), Success)

    [spec] = store.saved_specs
    assert isinstance(spec, DeploymentSpec)
    scope = spec.target_scope
    assert (scope.provider, scope.region, spec.topology.iac_provider) == expected
