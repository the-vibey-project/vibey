# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Starting existing code at REVIEW: replayable, and refused anywhere else."""

from dataclasses import replace
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from tests.application.test_project_kickoff_with_spec import Specs
from tests.fakes.app import InMemoryResourcesFactory
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.services.project_kickoff import ProjectKickoff
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.unknown_project import UnknownProject
from vibey.domain.engine.models.wrong_phase import WrongPhase
from vibey.domain.engine.services.design_spec import DesignSpec
from vibey.domain.engine.services.direct_build_rules import DirectBuildRules


def _spec() -> DesignSpec:
    return DirectBuildRules().spec("A greeter")


async def test_starting_at_review_twice_queues_one_demo(tmp_path: Path) -> None:
    resources = InMemoryResourcesFactory.wired()
    project = await resources.projects.create("p", tmp_path, max_cycles=3, config={})

    async def start(project_id: UUID) -> ProjectRecord:
        return await ProjectKickoff.start_in_review(
            projects=resources.projects,
            specs=Specs(),
            jobs=resources.jobs,
            project_id=project_id,
            spec=_spec(),
            run_commands=("make test",),
        )

    first = await start(project.project_id)
    again = await start(project.project_id)

    assert first.phase is again.phase is Phase.REVIEW
    jobs = await resources.jobs.list_for_cycle(project.project_id, cycle=1, kind="review.demo")
    assert len(jobs) == 1
    with pytest.raises(UnknownProject):
        await start(uuid4())


@pytest.mark.parametrize(("cycle", "phase"), [(4, Phase.INTAKE), (1, Phase.DESIGN)])
async def test_starting_at_review_is_refused(tmp_path: Path, cycle: int, phase: Phase) -> None:
    resources = InMemoryResourcesFactory.wired()
    project = await resources.projects.create("p", tmp_path, max_cycles=3, config={})
    # Cycle 4 of 3 is past the cap, which the phase guard refuses.
    resources.projects.write(replace(project, cycle=cycle))
    if phase is not Phase.INTAKE:
        await resources.projects.transition(project.project_id, expected=Phase.INTAKE, to=phase)

    with pytest.raises(WrongPhase):
        await ProjectKickoff.start_in_review(
            projects=resources.projects,
            specs=Specs(),
            jobs=resources.jobs,
            project_id=project.project_id,
            spec=_spec(),
            run_commands=(),
        )
