# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The REVIEW and VISUAL_DESIGN fakes answer from a script and write where production writes."""

from pathlib import Path
from uuid import uuid4

import pytest

from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.review import InMemoryReviewArtifactWriter, ScriptedAutomatedReviewRunner
from tests.fakes.visual import InMemoryVisualInventoryRepository, ScriptedInventoryProducer
from vibey.application.engine.models.automated_finding import AutomatedFinding
from vibey.domain.engine.models.ambiguity import Ambiguity
from vibey.domain.engine.models.severity import Severity
from vibey.domain.engine.services.visual_inventory import VisualInventory
from vibey.infrastructure.engine.services.file_review_artifact_writer import (
    FileReviewArtifactWriter,
)


async def test_review_runner_returns_scripted_findings_per_cycle() -> None:
    project = uuid4()
    finding = AutomatedFinding("security", "x", Severity.HIGH, Ambiguity.CLEAR)
    runner = ScriptedAutomatedReviewRunner({(project, 2): (finding,)})

    assert await runner.run_automated_reviews(project, 1) == ()
    assert await runner.run_automated_reviews(project, 2) == (finding,)
    assert runner.runs == [(project, 1), (project, 2)]


async def test_artifact_writer_writes_where_the_real_writer_writes(tmp_path: Path) -> None:
    projects = InMemoryProjectRepository()
    fake_home, real_home = tmp_path / "fake", tmp_path / "real"
    ours = await projects.create("a", fake_home, max_cycles=3, config={})
    theirs = await projects.create("b", real_home, max_cycles=3, config={})
    artifacts = {"DEMO.md": "demo", "evidence/coverage.json": "{}"}
    fake = InMemoryReviewArtifactWriter(projects)

    wrote = await fake.write_review_artifacts(ours.project_id, 2, artifacts)
    real = await FileReviewArtifactWriter(projects).write_review_artifacts(
        theirs.project_id, 2, artifacts
    )

    assert {k: v.relative_to(fake_home.resolve()) for k, v in wrote.items()} == {
        k: v.relative_to(real_home.resolve()) for k, v in real.items()
    }
    assert wrote["DEMO.md"].read_text() == "demo"
    assert fake.written == [(ours.project_id, 2, artifacts, ())]
    assert fake.files == artifacts
    with pytest.raises(LookupError):
        await fake.write_review_artifacts(uuid4(), 1, artifacts)


async def test_artifact_writer_marks_executables(tmp_path: Path) -> None:
    projects = InMemoryProjectRepository()
    project = await projects.create("a", tmp_path, max_cycles=3, config={})
    writer = InMemoryReviewArtifactWriter(projects)

    wrote = await writer.write_review_artifacts(
        project.project_id, 1, {"run-it.sh": "#!/bin/sh", "a.md": "a"}, executable=("run-it.sh",)
    )

    assert wrote["run-it.sh"].stat().st_mode & 0o111 == 0o111
    assert wrote["a.md"].stat().st_mode & 0o111 == 0
    assert writer.executables == ["run-it.sh"]


async def test_inventory_repository_round_trips_and_records_publication() -> None:
    project = uuid4()
    repository = InMemoryVisualInventoryRepository({project})
    inventory = VisualInventory(())

    assert await repository.load(project, 1) is None
    await repository.save(project, 1, inventory)
    await repository.publish(project, 1, inventory)

    assert await repository.load(project, 1) is inventory
    assert repository.published == [(project, 1, inventory)]
    with pytest.raises(LookupError):
        await repository.load(uuid4(), 1)


async def test_inventory_producer_returns_its_result_and_records_the_events() -> None:
    inventory = VisualInventory(())
    producer = ScriptedInventoryProducer(inventory)

    assert await producer.inventory([]) is inventory
    assert producer.inputs == [()]
