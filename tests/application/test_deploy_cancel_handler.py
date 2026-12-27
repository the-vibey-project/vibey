# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import dataclasses
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from tests.fakes.deploy import FaultyCloudClient
from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.queue import FakeHumanGateRepository, FakeJobRepository, InMemoryQueueStore
from tests.fakes.system import FakeClock
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.azure_discovery_result import AzureDiscoveryResult
from vibey.application.engine.models.defer import Defer
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.deploy_cancel_handler import DeployCancelHandler
from vibey.application.engine.services.interfaces.deploy_cancel_handler_interface import (
    DeployCancelHandlerInterface,
)
from vibey.domain.engine.models.cost_boundary import CostBoundary
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.identity_authority import IdentityAuthority
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.recovery_policy import RecoveryPolicy
from vibey.domain.engine.models.topology_config import TopologyConfig
from vibey.domain.engine.models.verification_contract import VerificationContract
from vibey.domain.engine.services.azure_target_scope import AzureTargetScope
from vibey.domain.engine.services.deployment_consent import DeploymentConsent
from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.domain.engine.services.hub_scope_support import HubScopeSupport
from vibey.domain.engine.services.job import Job
from vibey.infrastructure.engine.services.in_memory_azure_client_adapter import (
    InMemoryAzureClientAdapter,
)

NOW = datetime(2026, 8, 15, tzinfo=UTC)


class _Reporting(InMemoryAzureClientAdapter):
    """The in-memory cloud, whose discovery reports what it actually holds."""

    async def discover_environment(self, scope: AzureTargetScope) -> AzureDiscoveryResult:
        found = await super().discover_environment(scope)
        return dataclasses.replace(found, existing_resources=tuple(self.resources))


def _spec() -> DeploymentSpec:
    return DeploymentSpec(
        spec_id="spec-1",
        version="1.0",
        target_scope=AzureTargetScope("tenant-1", "sub-1", "rg-1", "dev", "eastus"),
        identity=IdentityAuthority("workload_identity", "id-1", ("Contributor",)),
        topology=TopologyConfig("container_app", "bicep", "Standard_B1s"),
        recovery_policy=RecoveryPolicy("revision", True),
        verification=VerificationContract("/health", ("curl /health",), 30),
        cost_boundary=CostBoundary(100.0, 10.0),
        secret_references=("vault:app/db",),
    )


class _World:
    def __init__(self) -> None:
        self.clock = FakeClock(NOW)
        self.store = InMemoryQueueStore(clock=self.clock)
        self.jobs = FakeJobRepository(store=self.store)
        self.gates = FakeHumanGateRepository(store=self.store)
        self.projects = InMemoryProjectRepository()
        self.repo = InMemoryLedgerRepository(None)
        self.ledger = LedgerViews.deploy_execute(self.repo)
        self.inner = _Reporting()
        self.client = FaultyCloudClient(self.inner)
        self.spec: DeploymentSpec | None = _spec()
        self.consent: DeploymentConsent | None = DeploymentConsent(
            "c-1", _spec().scope_digest(), "user", NOW, True
        )
        self.project_id: UUID = uuid4()

    async def start(self, phase: Phase = Phase.DEPLOY_EXECUTE) -> "_World":
        project = await self.projects.create("demo", Path("/srv/demo"), max_cycles=1, config={})
        self.project_id = project.project_id
        await self.projects.transition(self.project_id, expected=Phase.INTAKE, to=phase)
        return self

    async def enqueue(self, kind: str, key: str = "k") -> JobRecord:
        return await self.jobs.enqueue(
            EnqueueRequest(
                project_id=self.project_id,
                cycle=1,
                phase=Phase.DEPLOY_EXECUTE,
                kind=kind,
                idempotency_key=Job.idempotency_key(self.project_id, 1, kind, key),
                requirement={"effort": "high"},
            )
        )

    async def verified(self) -> None:
        """What a successful DEPLOY_EXECUTE leaves behind."""
        assert self.spec is not None and self.consent is not None
        await self.inner.execute_plan(self.spec, self.consent)
        await self.ledger.append_event(
            project_id=self.project_id,
            cycle=1,
            job_id=uuid4(),
            kind=EventKind.ARTIFACT_PRODUCED,
            payload={"artifact_type": "deployment_verification"},
        )

    def handler(self, **overrides: object) -> DeployCancelHandler:
        arguments: dict[str, object] = {
            "ledgers": {Phase.DEPLOY_EXECUTE: self.ledger},
            "jobs": self.jobs,
            "gates": self.gates,
            "projects": self.projects,
            "cloud_client": self.client,
            "clock": self.clock,
            "spec_provider": lambda _pid: self.spec,
            "consent_provider": lambda _pid: self.consent,
        }
        arguments.update(overrides)
        return DeployCancelHandler(**arguments)  # type: ignore[arg-type]

    async def decisions(self) -> list[str]:
        return [
            str(e.payload["decision"])
            for e in await self.ledger.all_for_project(self.project_id)
            if e.kind is EventKind.DECISION_RECORDED
        ]

    async def reason(self) -> str:
        return str((await self.ledger.all_for_project(self.project_id))[-1].payload["reason"])

    async def phase(self) -> Phase:
        project = await self.projects.get(self.project_id)
        assert project is not None
        return project.phase


@pytest.mark.asyncio
async def test_cancel_releases_resources_under_the_recorded_consent() -> None:
    world = await _World().start()
    await world.verified()
    job = await world.enqueue("deploy.cancel")

    outcome = await world.handler().handle(job)

    assert outcome == Success({"status": "cancelled", "released": True})
    assert world.client.deleted_resources == ["spec-1"]
    assert await world.decisions() == ["deployment_resources_released", "deployment_cancelled"]
    assert await world.phase() is Phase.ABANDONED


@pytest.mark.asyncio
async def test_resources_vibey_never_applied_are_left_alone() -> None:
    world = await _World().start()
    assert world.spec is not None and world.consent is not None
    await world.inner.execute_plan(world.spec, world.consent)
    skipped = await world.enqueue("deploy.execute")
    await world.jobs.claim(world.project_id, owner="w", lease=timedelta(minutes=2))
    await world.jobs.ack(skipped.id, owner="w")
    await world.ledger.append_event(
        project_id=world.project_id,
        cycle=1,
        job_id=skipped.id,
        kind=EventKind.DECISION_RECORDED,
        payload={"decision": "deployment_execute_skipped"},
    )
    await world.enqueue("deploy.graph", "queued")
    job = await world.enqueue("deploy.cancel")

    outcome = await world.handler().handle(job)

    assert outcome == Success({"status": "cancelled", "released": False})
    assert world.client.deleted_resources == []
    assert "not created by it" in await world.reason()


@pytest.mark.asyncio
async def test_a_failed_apply_counts_as_applied() -> None:
    world = await _World().start()
    assert world.spec is not None and world.consent is not None
    await world.inner.execute_plan(world.spec, world.consent)
    execute = await world.enqueue("deploy.execute")
    await world.jobs.claim(world.project_id, owner="w", lease=timedelta(minutes=2))
    await world.jobs.ack(execute.id, owner="w")
    job = await world.enqueue("deploy.cancel")

    outcome = await world.handler().handle(job)

    assert outcome == Success({"status": "cancelled", "released": True})


@pytest.mark.asyncio
async def test_cancel_with_nothing_deployed_just_abandons() -> None:
    world = await _World().start()
    job = await world.enqueue("deploy.cancel")

    outcome = await world.handler().handle(job)

    assert outcome == Success({"status": "cancelled", "released": False})
    assert await world.reason() == "discovery found no deployed resources"
    assert world.client.deleted_resources == []


@pytest.mark.asyncio
async def test_a_replay_after_the_release_still_reports_it() -> None:
    world = await _World().start()
    job = await world.enqueue("deploy.cancel")
    await world.ledger.append_event(
        project_id=world.project_id,
        cycle=1,
        job_id=job.id,
        kind=EventKind.DECISION_RECORDED,
        payload={"decision": "deployment_resources_released"},
    )

    outcome = await world.handler().handle(job)

    assert outcome == Success({"status": "cancelled", "released": True})


@pytest.mark.asyncio
@pytest.mark.parametrize("provider", [None, lambda _pid: None])
async def test_cancel_without_a_spec_abandons(provider: object) -> None:
    world = await _World().start()
    job = await world.enqueue("deploy.cancel")

    outcome = await world.handler(spec_provider=provider).handle(job)

    assert outcome == Success({"status": "cancelled", "released": False})
    assert "nothing was deployed" in await world.reason()


async def _parked(world: _World) -> tuple[JobRecord, Park]:
    await world.verified()
    world.consent = DeploymentConsent("c-2", "another-digest", "user", NOW, True)
    job = await world.enqueue("deploy.cancel")
    outcome = await world.handler().handle(job)
    assert isinstance(outcome, Park) and outcome.gate is not None
    return job, outcome


@pytest.mark.asyncio
async def test_cancel_parks_when_resources_exist_without_matching_consent() -> None:
    world = await _World().start()

    _job, outcome = await _parked(world)

    assert outcome.request.kind == "deploy_cancel_unreleased"
    assert outcome.request.options == ("abandon_keep_resources", "keep_deployment")
    assert outcome.request.default_answer == "keep_deployment"
    assert "**Resources found**: 1" in outcome.request.prompt
    assert await world.decisions() == ["deployment_cancel_needs_decision"]
    assert await world.phase() is Phase.DEPLOY_EXECUTE
    assert world.client.deleted_resources == []
    assert outcome.request.kind in HubScopeSupport.SPEND_GATE_KINDS


@pytest.mark.asyncio
async def test_no_consent_provider_counts_as_no_consent() -> None:
    world = await _World().start()
    await world.verified()
    job = await world.enqueue("deploy.cancel")

    outcome = await world.handler(consent_provider=None).handle(job)

    assert isinstance(outcome, Park)


@pytest.mark.asyncio
async def test_an_unanswered_gate_parks_again_without_a_second_gate() -> None:
    world = await _World().start()
    job, first = await _parked(world)

    again = await world.handler().handle(job)

    assert isinstance(again, Park) and again.request.kind == first.request.kind
    assert len(world.store.gates) == 1


@pytest.mark.asyncio
async def test_the_operator_abandons_and_keeps_the_resources() -> None:
    world = await _World().start()
    job, parked = await _parked(world)
    assert parked.gate is not None
    await world.gates.answer(
        parked.gate.gate_id,
        answer={"choice": "abandon_keep_resources"},
        answered_by="operator",
    )

    outcome = await world.handler().handle(job)

    assert outcome == Success({"status": "cancelled", "released": False})
    assert "keep the resources" in await world.reason()
    assert await world.phase() is Phase.ABANDONED


@pytest.mark.asyncio
async def test_the_operator_withdraws_the_cancel() -> None:
    world = await _World().start()
    job, parked = await _parked(world)
    assert parked.gate is not None
    await world.gates.answer(
        parked.gate.gate_id, answer={"choice": "keep_deployment"}, answered_by="operator"
    )

    outcome = await world.handler().handle(job)

    assert outcome == Success({"status": "cancel_withdrawn"})
    assert (await world.decisions())[-1] == "deployment_cancel_withdrawn"
    assert await world.phase() is Phase.DEPLOY_EXECUTE


@pytest.mark.asyncio
async def test_cancel_defers_while_deploy_execute_holds_its_lease() -> None:
    world = await _World().start()
    execute = await world.enqueue("deploy.execute")
    await world.jobs.claim(world.project_id, owner="w", lease=timedelta(minutes=2))
    job = await world.enqueue("deploy.cancel")

    outcome = await world.handler().handle(job)

    assert isinstance(outcome, Defer)
    assert outcome.retry_at == NOW + timedelta(seconds=30)
    assert str(execute.id) in outcome.detail
    assert await world.decisions() == []


@pytest.mark.asyncio
async def test_a_replay_after_finishing_changes_nothing() -> None:
    world = await _World().start()
    job = await world.enqueue("deploy.cancel")
    await world.handler().handle(job)
    before = await world.decisions()

    outcome = await world.handler().handle(job)

    assert outcome == Success({"status": "cancelled", "released": False, "replayed": True})
    assert await world.decisions() == before


@pytest.mark.asyncio
async def test_an_already_abandoned_project_is_only_recorded() -> None:
    world = await _World().start(Phase.ABANDONED)
    job = await world.enqueue("deploy.cancel")

    outcome = await world.handler().handle(job)

    assert outcome == Success({"status": "cancelled", "released": False})


@pytest.mark.asyncio
async def test_cancel_outside_a_deployment_phase_is_refused() -> None:
    world = await _World().start(Phase.REVIEW)
    job = await world.enqueue("deploy.cancel")

    outcome = await world.handler().handle(job)

    assert outcome == Success({"status": "refused"})
    assert await world.decisions() == ["deployment_cancel_refused"]
    assert await world.phase() is Phase.REVIEW


@pytest.mark.asyncio
async def test_wrong_kind_missing_ledger_and_unknown_project_are_our_bug() -> None:
    world = await _World().start()
    job = await world.enqueue("deploy.cancel")
    unknown = dataclasses.replace(job, id=uuid4(), project_id=uuid4())
    world.spec = None

    for outcome in (
        await world.handler().handle(dataclasses.replace(job, kind="deploy.execute")),
        await world.handler(ledgers={}).handle(job),
        await world.handler().handle(dataclasses.replace(job, phase="retired")),
        await world.handler().handle(unknown),
    ):
        assert isinstance(outcome, Failure)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("decision", "status"),
    [
        ("deployment_cancel_withdrawn", "cancel_withdrawn"),
        ("deployment_cancel_refused", "refused"),
    ],
)
async def test_a_replay_answers_what_was_decided(decision: str, status: str) -> None:
    world = await _World().start()
    job = await world.enqueue("deploy.cancel")
    for kind, job_id, payload in (
        (EventKind.ARTIFACT_PRODUCED, job.id, {}),
        (EventKind.DECISION_RECORDED, job.id, {"decision": "deployment_cancel_needs_decision"}),
        (EventKind.DECISION_RECORDED, job.id, {"decision": decision}),
    ):
        await world.ledger.append_event(
            project_id=world.project_id, cycle=1, job_id=job_id, kind=kind, payload=payload
        )

    outcome = await world.handler().handle(job)

    assert outcome == Success({"status": status, "replayed": True})


def test_the_handler_satisfies_its_interface() -> None:
    assert isinstance(_World().handler(), DeployCancelHandlerInterface)
