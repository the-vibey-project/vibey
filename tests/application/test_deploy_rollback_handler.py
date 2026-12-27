# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import dataclasses
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from tests.fakes.deploy import FaultyCloudClient, InMemoryDeploymentStateStore
from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.queue import FakeHumanGateRepository, FakeJobRepository, InMemoryQueueStore
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.deploy_step import DeployStep
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.deploy_rollback_handler import DeployRollbackHandler
from vibey.application.engine.services.interfaces.deploy_rollback_handler_interface import (
    DeployRollbackHandlerInterface,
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
from vibey.domain.engine.services.deployment_spec_codec import DeploymentSpecCodec
from vibey.domain.engine.services.hub_scope_support import HubScopeSupport
from vibey.domain.engine.services.job import Job

NOW = datetime(2026, 8, 15, tzinfo=UTC)
CODEC = DeploymentSpecCodec()


def _spec(spec_id: str) -> DeploymentSpec:
    return DeploymentSpec(
        spec_id=spec_id,
        version="1.0",
        target_scope=AzureTargetScope("tenant-1", "sub-1", "rg-1", "dev", "eastus"),
        identity=IdentityAuthority("workload_identity", "id-1", ("Contributor",)),
        topology=TopologyConfig("container_app", "bicep", "Standard_B1s"),
        recovery_policy=RecoveryPolicy("revision", True),
        verification=VerificationContract("/health", ("curl /health",), 30),
        cost_boundary=CostBoundary(100.0, 10.0),
        secret_references=("vault:app/db",),
    )


A = _spec("spec-a")
B = _spec("spec-b")


class _World:
    def __init__(self, client: FaultyCloudClient | None = None) -> None:
        self.store = InMemoryQueueStore()
        self.jobs = FakeJobRepository(store=self.store)
        self.gates = FakeHumanGateRepository(store=self.store)
        self.ledger = LedgerViews.deploy_review(InMemoryLedgerRepository(None))
        self.client = client or FaultyCloudClient()
        self.specs = InMemoryDeploymentStateStore()
        self.consent: DeploymentConsent | None = DeploymentConsent(
            "c-1", A.scope_digest(), "user", NOW, True
        )
        self.project_id: UUID = uuid4()

    async def verify(self, deployed: DeploymentSpec, **extra: object) -> None:
        payload: dict[str, object] = {
            "artifact_type": "deployment_verification",
            "spec": CODEC.to_payload(deployed),
            "spec_digest": CODEC.digest(deployed),
        }
        payload.update(extra)
        await self.ledger.append_event(
            project_id=self.project_id,
            cycle=1,
            job_id=uuid4(),
            kind=EventKind.ARTIFACT_PRODUCED,
            payload=payload,
        )

    async def job(self, *, deployed: DeploymentSpec = B) -> JobRecord:
        return await self.jobs.enqueue(
            EnqueueRequest(
                project_id=self.project_id,
                cycle=1,
                phase=Phase.DEPLOY_REVIEW,
                kind="deploy.rollback",
                idempotency_key=Job.idempotency_key(self.project_id, 1, "deploy.rollback", "1"),
                payload={"from_spec_digest": CODEC.digest(deployed)},
                requirement={"effort": "low"},
            )
        )

    def handler(self, **overrides: object) -> DeployRollbackHandler:
        arguments: dict[str, object] = {
            "ledger": self.ledger,
            "jobs": self.jobs,
            "gates": self.gates,
            "cloud_client": self.client,
            "spec_store": self.specs,
            "consent_provider": lambda _pid: self.consent,
        }
        arguments.update(overrides)
        return DeployRollbackHandler(**arguments)  # type: ignore[arg-type]

    async def events(self, kind: EventKind) -> list[dict[str, object]]:
        return [
            dict(e.payload)
            for e in await self.ledger.all_for_project(self.project_id)
            if e.kind is kind
        ]

    def enqueued(self) -> list[tuple[str, dict[str, object]]]:
        return [
            (job.kind, dict(job.payload))
            for job, _ in self.jobs.rows()
            if job.kind != "deploy.rollback"
        ]


async def _history(world: _World) -> None:
    await world.verify(A)
    await world.verify(B)


@pytest.mark.asyncio
async def test_rollback_reapplies_the_last_earlier_verified_state() -> None:
    world = _World()
    await _history(world)
    job = await world.job()

    outcome = await world.handler().handle(job)

    assert outcome == Success({"status": "rolled_back", "to_spec_digest": CODEC.digest(A)})
    assert world.specs.load_spec(world.project_id) == A
    newest = (await world.events(EventKind.ARTIFACT_PRODUCED))[-1]
    assert newest["rolled_back_from"] == CODEC.digest(B)
    assert [d["decision"] for d in await world.events(EventKind.DECISION_RECORDED)] == [
        "deployment_rolled_back"
    ]


@pytest.mark.asyncio
async def test_an_identical_earlier_state_is_skipped() -> None:
    world = _World()
    await world.verify(A)
    await world.verify(B)
    await world.verify(B)

    outcome = await world.handler().handle(await world.job())

    assert outcome == Success({"status": "rolled_back", "to_spec_digest": CODEC.digest(A)})


@pytest.mark.asyncio
async def test_no_earlier_state_parks_the_no_target_gate() -> None:
    world = _World()
    await world.verify(B)

    outcome = await world.handler().handle(await world.job())

    assert isinstance(outcome, Park)
    assert outcome.request.kind == "deploy_rollback_no_target"
    assert "0 earlier verification(s)" in outcome.request.prompt
    assert outcome.request.default_answer == "keep_current"
    assert world.client.steps_run == []
    for kind in ("deploy_rollback_no_target", "deploy_rollback_needs_consent"):
        assert kind in HubScopeSupport.SPEND_GATE_KINDS


@pytest.mark.asyncio
async def test_unreadable_earlier_verifications_are_counted() -> None:
    world = _World()
    await world.verify(A, spec=None)
    await world.verify(A, spec={"spec_id": "half"})
    await world.verify(B)

    outcome = await world.handler().handle(await world.job())

    assert isinstance(outcome, Park)
    assert "2 earlier verification(s)" in outcome.request.prompt


@pytest.mark.asyncio
@pytest.mark.parametrize("missing", [True, False])
async def test_consent_that_does_not_cover_the_earlier_state_parks(missing: bool) -> None:
    world = _World()
    await _history(world)
    world.consent = DeploymentConsent("c-2", "another-digest", "user", NOW, True)
    overrides: dict[str, object] = {"consent_provider": None} if missing else {}

    outcome = await world.handler(**overrides).handle(await world.job())

    assert isinstance(outcome, Park)
    assert outcome.request.kind == "deploy_rollback_needs_consent"
    assert A.scope_digest() in outcome.request.prompt
    assert world.client.steps_run == []


@pytest.mark.asyncio
async def test_an_unanswered_gate_parks_again_without_a_second_gate() -> None:
    world = _World()
    await world.verify(B)
    job = await world.job()
    await world.handler().handle(job)

    again = await world.handler().handle(job)

    assert isinstance(again, Park)
    assert len(world.store.gates) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("consented", "answer", "enqueued"),
    [
        (True, {"choice": "cancel_deployment"}, [("deploy.cancel", {})]),
        (True, {"choice": "keep_current"}, []),
        (
            False,
            {"verdict": "loop_deploy_design"},
            [("deploy.route", {"action": "loop_deploy_design"})],
        ),
        (False, {"choice": "something else"}, []),
    ],
)
async def test_an_answered_gate_routes_and_records_the_withdrawal(
    consented: bool, answer: dict[str, object], enqueued: list[tuple[str, dict[str, object]]]
) -> None:
    world = _World()
    if consented:
        await world.verify(B)
    else:
        await _history(world)
        world.consent = None
    job = await world.job()
    parked = await world.handler().handle(job)
    assert isinstance(parked, Park) and parked.gate is not None
    await world.gates.answer(parked.gate.gate_id, answer=answer, answered_by="operator")
    choice = str(next(iter(answer.values())))

    outcome = await world.handler().handle(job)
    replay = await world.handler().handle(job)

    assert outcome == Success({"status": "rollback_withdrawn", "choice": choice})
    assert replay == Success({"status": "rollback_withdrawn", "choice": choice, "replayed": True})
    assert world.enqueued() == enqueued


@pytest.mark.asyncio
@pytest.mark.parametrize("deployed", [A, None])
async def test_a_stale_or_empty_history_is_refused(deployed: DeploymentSpec | None) -> None:
    world = _World()
    if deployed is not None:
        await _history(world)
    job = await world.job(deployed=A)

    outcome = await world.handler().handle(job)
    replay = await world.handler().handle(job)

    assert outcome == Success({"status": "refused"})
    assert replay == Success({"status": "refused", "replayed": True})
    assert world.client.steps_run == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "client",
    [FaultyCloudClient(fail_at=DeployStep.APPLY), FaultyCloudClient(degrade_at_verify=True)],
)
async def test_a_failed_apply_records_a_finding(client: FaultyCloudClient) -> None:
    world = _World(client)
    await _history(world)

    outcome = await world.handler().handle(await world.job())

    assert isinstance(outcome, Failure)
    (finding,) = await world.events(EventKind.FINDING_RAISED)
    assert finding["failure_class"] == "recovery_outside_runbook"
    assert world.specs.load_spec(world.project_id) is None


@pytest.mark.asyncio
async def test_a_replay_after_success_changes_nothing() -> None:
    world = _World()
    await _history(world)
    job = await world.job()
    await world.handler().handle(job)
    before = await world.events(EventKind.DECISION_RECORDED)

    outcome = await world.handler().handle(job)

    assert outcome == Success(
        {"status": "rolled_back", "to_spec_digest": CODEC.digest(A), "replayed": True}
    )
    assert await world.events(EventKind.DECISION_RECORDED) == before


@pytest.mark.asyncio
async def test_a_replay_after_the_artifact_records_only_the_decision() -> None:
    world = _World()
    await _history(world)
    job = await world.job()
    await world.ledger.append_event(
        project_id=world.project_id,
        cycle=1,
        job_id=job.id,
        kind=EventKind.ARTIFACT_PRODUCED,
        payload={
            "artifact_type": "deployment_verification",
            "spec_digest": CODEC.digest(A),
            "rolled_back_from": CODEC.digest(B),
            "spec_id": A.spec_id,
        },
    )

    outcome = await world.handler().handle(job)

    assert isinstance(outcome, Success) and outcome.result["replayed"] is True
    (decision,) = await world.events(EventKind.DECISION_RECORDED)
    assert decision["decision"] == "deployment_rolled_back"
    assert world.client.steps_run == []


@pytest.mark.asyncio
async def test_wrong_kind_and_wrong_phase_are_our_bug() -> None:
    world = _World()
    job = await world.job()

    for bad in (
        dataclasses.replace(job, kind="deploy.execute"),
        dataclasses.replace(job, phase=Phase.DEPLOY_EXECUTE),
    ):
        assert isinstance(await world.handler().handle(bad), Failure)


def test_the_handler_satisfies_its_interface() -> None:
    assert isinstance(_World().handler(), DeployRollbackHandlerInterface)
