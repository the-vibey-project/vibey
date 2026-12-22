# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The scope a surface operation reads its caller from (#926)."""

import asyncio
import re
from dataclasses import dataclass, field
from pathlib import Path
from uuid import UUID

import pytest

from tests.infrastructure.surface_lanes.conftest import ServiceBackedMarker
from vibey.domain.engine.models.surface_caller import SurfaceCaller
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.services.interfaces.surface_caller_scope_interface import (
    SurfaceCallerScopeInterface,
)
from vibey.infrastructure.engine.services.surface_caller_scope import SurfaceCallerScope

PROJECT = UUID(int=1)
OTHER = UUID(int=2)
JOB = UUID(int=3)


def test_unbound_caller_has_only_the_process() -> None:
    assert SurfaceCallerScope(process="p").current() == SurfaceCaller(process="p")


def test_bind_sets_and_restores_even_on_error() -> None:
    scope = SurfaceCallerScope(process="p")

    with pytest.raises(RuntimeError), scope.bind(project_id=PROJECT, job_id=JOB) as bound:
        assert bound == scope.current() == SurfaceCaller("p", PROJECT, JOB)
        raise RuntimeError

    assert scope.current() == SurfaceCaller(process="p")


def test_bindings_nest() -> None:
    scope = SurfaceCallerScope(process="p")

    with scope.bind(project_id=PROJECT):
        with scope.bind(project_id=OTHER, job_id=JOB):
            assert scope.current() == SurfaceCaller("p", OTHER, JOB)
        assert scope.current() == SurfaceCaller("p", PROJECT)


async def test_each_task_sees_its_own_binding() -> None:
    scope = SurfaceCallerScope(process="p")
    both = asyncio.Barrier(2)

    async def bound(project: UUID) -> UUID | None:
        with scope.bind(project_id=project):
            await both.wait()
            return scope.current().project_id

    assert await asyncio.gather(bound(PROJECT), bound(OTHER)) == [PROJECT, OTHER]
    assert scope.current().project_id is None


def test_default_process_is_host_and_pid() -> None:
    assert re.fullmatch(r"[^:]+:\d+", SurfaceCallerScope.default_process())


def test_an_empty_process_is_refused() -> None:
    with pytest.raises(ValueError, match="process"):
        SurfaceCallerScope(process="")


def test_scope_satisfies_its_interface() -> None:
    scope = SurfaceCallerScope(process="p")

    assert isinstance(scope, SurfaceCallerScopeInterface)
    assert scope.process == "p"


@dataclass
class _Item:
    path: Path
    fixturenames: tuple[str, ...]
    marks: list[str] = field(default_factory=list)

    def add_marker(self, mark: pytest.MarkDecorator) -> None:
        self.marks.append(mark.name)


def test_the_conftest_marks_service_backed_items_under_this_directory_only() -> None:
    here = Path(__file__).parent
    backed = _Item(here / "test_x.py", ("amqp_url",))
    in_memory = _Item(here / "test_x.py", ("memory_amqp",))
    elsewhere = _Item(here.parent / "test_y.py", ("cache_url",))

    ServiceBackedMarker(here).apply([backed, in_memory, elsewhere])  # type: ignore[list-item]

    assert (backed.marks, in_memory.marks, elsewhere.marks) == (["integration"], [], [])


def test_an_in_memory_item_is_not_marked(
    memory_amqp: InMemoryAmqpClient, request: pytest.FixtureRequest
) -> None:
    assert request.node.get_closest_marker("integration") is None
