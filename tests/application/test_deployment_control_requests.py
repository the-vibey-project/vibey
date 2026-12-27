# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import dataclasses
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from tests.application.test_deploy_execute_handler import _sample_spec
from tests.fakes.deploy import InMemoryDeploymentStateStore
from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.queue import FakeJobRepository
from vibey.application.engine.contracts.deployment_control_request import DeploymentControlRequest
from vibey.application.engine.models.deployment_control_refused import DeploymentControlRefused
from vibey.application.engine.services.deployment_control_requests import (
    DeploymentControlRequests,
)
from vibey.application.engine.services.interfaces.deployment_control_requests_interface import (
    DeploymentControlRequestsInterface,
)
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.unknown_project import UnknownProject
from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase
from vibey.domain.engine.models.wrong_phase import WrongPhase


class _World:
    def __init__(self) -> None:
        self.projects = InMemoryProjectRepository()
        self.jobs = FakeJobRepository()
        self.ledger = LedgerViews.deploy_execute(InMemoryLedgerRepository(None))
        self.specs = InMemoryDeploymentStateStore()
        self.project_id: UUID = uuid4()
        self.requests = DeploymentControlRequests(
            projects=self.projects,
            jobs=self.jobs,
            ledger=self.ledger,
            spec_provider=self.specs.load_spec,
        )

    async def start(self, phase: Phase) -> "_World":
        project = await self.projects.create("demo", Path("/srv/demo"), max_cycles=1, config={})
        self.project_id = project.project_id
        await self.projects.transition(self.project_id, expected=Phase.INTAKE, to=phase)
        return self

    async def record(
        self, kind: EventKind, payload: dict[str, object], job_id: UUID | None = None
    ) -> None:
        await self.ledger.append_event(
            project_id=self.project_id,
            cycle=1,
            job_id=job_id or uuid4(),
            kind=kind,
            payload=payload,
        )

    def job(self, job_id: UUID) -> tuple[str, dict[str, object]]:
        row = next(job for job, _ in self.jobs.rows() if job.id == job_id)
        return row.kind, dict(row.payload)


@pytest.mark.asyncio
async def test_plan_enqueues_one_job_per_spec() -> None:
    world = await _World().start(Phase.DEPLOY_DESIGN)
    spec = _sample_spec()
    await world.specs.save_spec(world.project_id, spec)

    first = await world.requests.request_plan(world.project_id)
    again = await world.requests.request_plan(world.project_id)
    await world.specs.save_spec(world.project_id, dataclasses.replace(spec, version="2.0"))
    changed = await world.requests.request_plan(world.project_id)

    assert first.job_id == again.job_id != changed.job_id
    assert first == DeploymentControlRequest(
        first.job_id, "deploy.plan", Phase.DEPLOY_DESIGN, first.subject
    )
    assert first.subject.startswith("plan:")
    assert world.job(first.job_id) == ("deploy.plan", {})


@pytest.mark.asyncio
async def test_plan_needs_a_spec() -> None:
    world = await _World().start(Phase.DEPLOY_DESIGN)

    with pytest.raises(DeploymentControlRefused, match="has not synthesized one"):
        await world.requests.request_plan(world.project_id)

    assert not world.jobs.rows()


@pytest.mark.asyncio
@pytest.mark.parametrize("phase", [Phase.DEPLOY_DESIGN, Phase.DEPLOY_EXECUTE, Phase.DEPLOY_REVIEW])
async def test_cancel_enqueues_once_per_cycle(phase: Phase) -> None:
    world = await _World().start(phase)

    first = await world.requests.request_cancel(world.project_id)
    again = await world.requests.request_cancel(world.project_id)

    assert first.job_id == again.job_id
    assert first.phase is phase
    assert world.job(first.job_id) == ("deploy.cancel", {})


@pytest.mark.asyncio
async def test_rollback_pins_the_state_it_rolls_back_from() -> None:
    world = await _World().start(Phase.DEPLOY_REVIEW)
    for digest in ("d-0", "d-1"):
        await world.record(
            EventKind.ARTIFACT_PRODUCED,
            {"artifact_type": "deployment_verification", "spec_digest": digest},
        )

    request = await world.requests.request_rollback(world.project_id)

    assert request.subject == "rollback:d-1"
    assert world.job(request.job_id) == ("deploy.rollback", {"from_spec_digest": "d-1"})


@pytest.mark.asyncio
@pytest.mark.parametrize("recorded", [False, True])
async def test_rollback_needs_a_recorded_spec(recorded: bool) -> None:
    world = await _World().start(Phase.DEPLOY_REVIEW)
    if recorded:
        await world.record(
            EventKind.ARTIFACT_PRODUCED, {"artifact_type": "deployment_verification"}
        )

    with pytest.raises(DeploymentControlRefused, match="whose spec was recorded"):
        await world.requests.request_rollback(world.project_id)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("verb", "phase", "message"),
    [
        (
            "plan",
            Phase.BUILD,
            "deploy plan applies in deploy_design, deploy_execute or deploy_review; "
            "the project is in build",
        ),
        (
            "cancel",
            Phase.DONE,
            "deploy cancel applies in deploy_design, deploy_execute or deploy_review; "
            "the project is in done",
        ),
        (
            "rollback",
            Phase.DEPLOY_EXECUTE,
            "deploy rollback applies in deploy_review; the project is in deploy_execute",
        ),
    ],
)
async def test_each_verb_refuses_the_wrong_phase(verb: str, phase: Phase, message: str) -> None:
    world = await _World().start(phase)

    with pytest.raises(WrongPhase) as refused:
        await getattr(world.requests, f"request_{verb}")(world.project_id)

    assert str(refused.value) == message
    assert not world.jobs.rows()


@pytest.mark.asyncio
async def test_a_phase_this_version_does_not_know_is_refused() -> None:
    world = await _World().start(Phase.DEPLOY_DESIGN)
    project = await world.projects.get(world.project_id)
    assert project is not None
    world.projects.write(dataclasses.replace(project, phase=UnrecognizedPhase("later")))

    with pytest.raises(WrongPhase, match="upgrade vibey"):
        await world.requests.request_cancel(world.project_id)


@pytest.mark.asyncio
async def test_an_unknown_project_is_refused() -> None:
    with pytest.raises(UnknownProject):
        await _World().requests.request_cancel(uuid4())


@pytest.mark.asyncio
async def test_latest_plan_reads_the_jobs_newest_plan_event() -> None:
    world = await _World().start(Phase.DEPLOY_DESIGN)
    job_id = uuid4()
    for decision, owner, spec_id in (
        ("deployment_plan_evaluated", job_id, "old"),
        ("deployment_plan_unknown", job_id, "new"),
        ("deployment_plan_evaluated", uuid4(), "other"),
    ):
        await world.record(
            EventKind.DECISION_RECORDED, {"decision": decision, "spec_id": spec_id}, owner
        )

    latest = await world.requests.latest_plan(world.project_id, job_id)

    assert latest is not None and latest["spec_id"] == "new"
    assert await world.requests.latest_plan(world.project_id, uuid4()) is None


@pytest.mark.asyncio
async def test_nothing_is_written_to_the_ledger() -> None:
    world = await _World().start(Phase.DEPLOY_DESIGN)
    await world.specs.save_spec(world.project_id, _sample_spec())

    await world.requests.request_plan(world.project_id)
    await world.requests.request_cancel(world.project_id)

    assert await world.ledger.all_for_project(world.project_id) == ()


def test_the_class_satisfies_its_interface() -> None:
    assert isinstance(_World().requests, DeploymentControlRequestsInterface)
