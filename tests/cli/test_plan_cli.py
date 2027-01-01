# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey plan show` and `vibey plan set-command`."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest
import typer
from typer.testing import CliRunner

from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.queue import FakeJobRepository
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.plan_command import PlanCommand
from vibey.domain.engine.models.phase import Phase


class _Ledger:
    def __init__(self) -> None:
        self.events: list[Any] = []

    async def record(self, **kwargs: Any) -> None:
        self.events.append(kwargs["event"])


async def _app(
    tmp_path: Path, jobs: FakeJobRepository | None = None
) -> tuple[PlanCommand, FakeJobRepository, _Ledger, UUID]:
    projects, ledger = InMemoryProjectRepository(), _Ledger()
    jobs = jobs or FakeJobRepository()
    project = await projects.create(
        "p",
        tmp_path,
        max_cycles=3,
        config={"gates": {"test_command": "uv run pytest"}},
    )
    await jobs.enqueue(
        EnqueueRequest(
            project_id=project.project_id,
            cycle=project.cycle,
            phase=Phase.BUILD,
            kind="build.implement",
            idempotency_key="k",
            work_item_id="ws",
            payload={
                "title": "skeleton",
                "verification": {"commands": ["uv run pytest a.py"], "criteria_checked": ["A"]},
            },
        )
    )

    @asynccontextmanager
    async def open_app() -> AsyncIterator[Any]:
        yield SimpleNamespace(projects=projects, jobs=jobs, build_ledger=ledger)

    return PlanCommand(open_app=open_app), jobs, ledger, project.project_id


async def test_the_plan_is_shown_and_a_command_can_be_corrected(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    command, jobs, ledger, project = await _app(tmp_path)

    await command.set_command(project, "ws", 1, "uv run pytest b.py")
    await command.show(project)

    out = capsys.readouterr().out
    assert "ws [ready] skeleton\n  [1] uv run pytest b.py" in out
    (job,) = await jobs.list_for_cycle(project, cycle=1, kind="build.implement")
    assert job.payload["verification"] == {
        "commands": ["uv run pytest b.py"],
        "criteria_checked": ["A"],
    }
    assert ledger.events[0].payload["rationale"] == "it was 'uv run pytest a.py'"


@pytest.mark.parametrize(
    ("item", "number", "text", "said"),
    [
        ("ws", 1, "pytest b.py", "without the project's runner"),
        ("ws", 2, "uv run pytest b.py", "no number 2"),
        ("nope", 1, "uv run pytest b.py", "no job of item"),
        ("ws", 1, "echo '", "cannot be split"),
        ("ws", 1, "  ", "is empty"),
    ],
)
async def test_a_change_that_cannot_be_made_says_why_and_changes_nothing(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    item: str,
    number: int,
    text: str,
    said: str,
) -> None:
    command, _, ledger, project = await _app(tmp_path)

    with pytest.raises(typer.Exit):
        await command.set_command(project, item, number, text)

    assert said in capsys.readouterr().err
    assert not ledger.events


async def test_a_running_item_is_not_rewritten(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    command, jobs, _, project = await _app(tmp_path)
    await jobs.claim(project, owner="w", lease=timedelta(minutes=1))

    with pytest.raises(typer.Exit):
        await command.set_command(project, "ws", 1, "uv run pytest b.py")

    assert "is running" in capsys.readouterr().err


async def test_an_unknown_project_is_named(tmp_path: Path) -> None:
    command, _, _, _ = await _app(tmp_path)
    for call in (command.show(UUID(int=0)), command.set_command(UUID(int=0), "ws", 1, "ls")):
        with pytest.raises(typer.Exit):
            await call


def test_both_commands_are_registered() -> None:
    result = CliRunner().invoke(Main.app, ["plan", "--help"])

    assert "show" in result.output and "set-command" in result.output


async def test_an_empty_plan_and_an_item_without_commands_are_said_plainly(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    command, jobs, _, project = await _app(tmp_path)
    (job,) = await jobs.list_for_cycle(project, cycle=1, kind="build.implement")
    await jobs.replace_payload(job.id, {"title": "bare", "verification": None})

    await command.show(project)
    with pytest.raises(typer.Exit):
        await command.set_command(project, "ws", 1, "uv run pytest b.py")
    jobs._jobs.clear()
    await command.show(project)

    out = capsys.readouterr()
    assert "ws [ready] bare\nnothing is planned for cycle 1" in out.out
    assert "has 0 command(s)" in out.err


class _TooLate(FakeJobRepository):
    """The job is claimed between being read and being written."""

    async def replace_payload(self, job_id: UUID, payload: object) -> bool:
        return False


async def test_a_job_that_starts_while_being_changed_is_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    command, _, ledger, project = await _app(tmp_path, _TooLate())

    with pytest.raises(typer.Exit):
        await command.set_command(project, "ws", 1, "uv run pytest b.py")

    assert "nothing changed" in capsys.readouterr().err
    assert not ledger.events


async def _waiting_pair(tmp_path: Path) -> tuple[PlanCommand, FakeJobRepository, _Ledger, UUID]:
    command, jobs, ledger, project = await _app(tmp_path)
    (first,) = await jobs.list_for_cycle(project, cycle=1, kind="build.implement")
    await jobs.enqueue(
        EnqueueRequest(
            project_id=project,
            cycle=1,
            phase=Phase.BUILD,
            kind="build.implement",
            idempotency_key="k2",
            work_item_id="feature",
            payload={"depends_on_items": ["ws"], "depends_why": {"ws": "a.py"}},
            depends_on=(first.id,),
        )
    )
    return command, jobs, ledger, project


async def test_a_dependency_of_a_waiting_item_can_be_removed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    command, jobs, ledger, project = await _waiting_pair(tmp_path)

    await command.remove_dependency(project, "feature", "ws")

    feature = [
        j
        for j in await jobs.list_for_cycle(project, cycle=1, kind="build.implement")
        if j.work_item_id == "feature"
    ][0]
    assert feature.payload["depends_on_items"] == []
    assert feature.payload["depends_why"] == {}
    assert jobs.dependencies[feature.id] == ()
    assert "feature no longer waits for ws" in capsys.readouterr().out
    assert "ws" in ledger.events[-1].payload["title"]


@pytest.mark.parametrize(
    ("item", "dependency", "said"),
    [
        ("nope", "ws", "no job of item"),
        ("ws", "feature", "does not wait for"),
    ],
)
async def test_a_dependency_that_is_not_there_says_so(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    item: str,
    dependency: str,
    said: str,
) -> None:
    command, _, ledger, project = await _waiting_pair(tmp_path)

    with pytest.raises(typer.Exit):
        await command.remove_dependency(project, item, dependency)

    assert said in capsys.readouterr().err
    assert not ledger.events


class _Started(FakeJobRepository):
    async def remove_dependencies(self, job_id: UUID, depends_on: object, payload: object) -> bool:
        return False


async def test_a_dependency_is_kept_once_the_item_has_started(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    command, jobs, ledger, project = await _app(tmp_path, _Started())
    await jobs.enqueue(
        EnqueueRequest(
            project_id=project,
            cycle=1,
            phase=Phase.BUILD,
            kind="build.implement",
            idempotency_key="k2",
            work_item_id="feature",
            payload={"depends_on_items": ["ws"]},
        )
    )

    with pytest.raises(typer.Exit):
        await command.remove_dependency(project, "feature", "ws")
    with pytest.raises(typer.Exit):
        await command.remove_dependency(UUID(int=0), "feature", "ws")

    assert "has started" in capsys.readouterr().err
    assert not ledger.events


def test_remove_dependency_is_registered() -> None:
    result = CliRunner().invoke(Main.app, ["plan", "--help"])

    assert "remove-dependency" in result.output
