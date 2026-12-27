# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""DeployDesignBridgeHandler: the deploy.design kind's production owner."""

from dataclasses import replace
from pathlib import Path
from uuid import UUID, uuid4

from tests.application.fakes import FakeJobRepository, make_job
from tests.fakes.projects import InMemoryProjectRepository
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.deploy_design_bridge_handler import DeployDesignBridgeHandler
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.job import Job


async def _project_in(projects: InMemoryProjectRepository, phase: Phase) -> UUID:
    record = await projects.create("demo", Path("/repo/demo"), max_cycles=3, config={})
    await projects.transition(record.project_id, expected=Phase.INTAKE, to=phase)
    return record.project_id


def _job(project_id: UUID) -> Job:
    return replace(make_job(project_id), kind="deploy.design", phase=Phase.DEPLOY)


async def test_rejects_wrong_kind() -> None:
    handler = DeployDesignBridgeHandler(
        jobs=FakeJobRepository(), projects=InMemoryProjectRepository()
    )

    outcome = await handler.handle(replace(_job(uuid4()), kind="deploy.interview"))

    assert outcome == Failure(FailureClass.VIBEY, "expected deploy.design job")


async def test_bridges_legacy_deploy_phase_and_enqueues_interview() -> None:
    jobs = FakeJobRepository()
    projects = InMemoryProjectRepository()
    project_id = await _project_in(projects, Phase.DEPLOY)
    handler = DeployDesignBridgeHandler(jobs=jobs, projects=projects)

    outcome = await handler.handle(_job(project_id))

    assert isinstance(outcome, Success)
    record = await projects.get(project_id)
    assert record is not None and record.phase is Phase.DEPLOY_DESIGN
    interviews = [j for j in jobs._jobs.values() if j.kind == "deploy.interview"]
    assert len(interviews) == 1
    assert interviews[0].phase is Phase.DEPLOY_DESIGN


async def test_cas_miss_still_enqueues_the_interview() -> None:
    jobs = FakeJobRepository()
    projects = InMemoryProjectRepository()
    project_id = await _project_in(projects, Phase.DEPLOY_DESIGN)
    handler = DeployDesignBridgeHandler(jobs=jobs, projects=projects)

    outcome = await handler.handle(_job(project_id))

    assert isinstance(outcome, Success)
    assert any(j.kind == "deploy.interview" for j in jobs._jobs.values())


async def test_projects_without_transition_attr_is_skipped() -> None:
    jobs = FakeJobRepository()
    handler = DeployDesignBridgeHandler(jobs=jobs, projects=object())

    outcome = await handler.handle(_job(uuid4()))

    assert isinstance(outcome, Success)
    assert any(j.kind == "deploy.interview" for j in jobs._jobs.values())
