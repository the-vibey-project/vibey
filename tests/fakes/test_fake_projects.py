# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The in-memory project repository (#406)."""

from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import pytest

from tests.fakes.observability import RecordingNotificationSink
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.system import FakeClock
from vibey.application.engine.services.interfaces.project_repository_interface import (
    ProjectRepositoryInterface,
)
from vibey.domain.engine.models.checkout_held import CheckoutHeld
from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.engine.repositories.postgres_project_repository import (
    PostgresProjectRepository,
)


async def _project(projects: InMemoryProjectRepository, path: Path, name: str = "p"):
    return await projects.create(name, path, max_cycles=5, config={"a": (1,)})


async def test_create_defaults_match_the_schema(tmp_path: Path) -> None:
    clock = FakeClock()
    projects = InMemoryProjectRepository(clock=clock)

    record = await _project(projects, tmp_path / "x" / "..")

    assert (record.phase, record.cycle, record.max_cycles) == (Phase.INTAKE, 1, 5)
    assert record.repo_path == tmp_path.resolve()
    assert record.config == {"a": [1]}
    assert record.created_at == record.updated_at == clock.now()
    assert await projects.get(record.project_id) == record
    assert await projects.get(uuid4()) is None


async def test_create_refuses_a_checkout_a_live_project_holds(tmp_path: Path) -> None:
    projects = InMemoryProjectRepository()
    holder = await _project(projects, tmp_path)

    with pytest.raises(CheckoutHeld) as refused:
        await _project(projects, tmp_path)

    assert (refused.value.holder_id, refused.value.holder_phase) == (holder.project_id, "intake")
    await projects.transition(holder.project_id, expected=Phase.INTAKE, to=Phase.ABANDONED)
    assert (await _project(projects, tmp_path)).project_id != holder.project_id


async def test_create_refuses_a_cycle_bound_below_the_first_cycle(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="max_cycles"):
        await InMemoryProjectRepository().create("p", tmp_path, max_cycles=-1, config={})


async def test_get_latest_is_the_newest_project(tmp_path: Path) -> None:
    clock = FakeClock()
    projects = InMemoryProjectRepository(clock=clock)
    assert await projects.get_latest() is None
    old = await _project(projects, tmp_path / "a")
    clock.advance(timedelta(seconds=1))
    new = await _project(projects, tmp_path / "b")

    assert await projects.get_latest() == new
    assert await projects.list_all() == (new, old)


async def test_transition_compare_and_sets_and_ledgers_the_move(tmp_path: Path) -> None:
    clock = FakeClock()
    projects = InMemoryProjectRepository(clock=clock)
    record = await _project(projects, tmp_path)
    clock.advance(timedelta(minutes=1))

    moved = await projects.transition(
        record.project_id, expected=Phase.INTAKE, to=Phase.DESIGN, cycle=2, guard="g"
    )

    assert (moved.phase, moved.cycle, moved.updated_at) == (Phase.DESIGN, 2, clock.now())
    (draft,) = projects.transition_drafts
    assert draft.payload == {"from": "intake", "to": "design", "cycle": 2, "guard": "g"}
    assert draft.produced_at == moved.updated_at


async def test_a_replayed_transition_raises_and_ledgers_nothing(tmp_path: Path) -> None:
    projects = InMemoryProjectRepository()
    record = await _project(projects, tmp_path)
    await projects.transition(record.project_id, expected=Phase.INTAKE, to=Phase.DESIGN)

    with pytest.raises(ValueError, match="is not in expected phase 'intake'"):
        await projects.transition(record.project_id, expected=Phase.INTAKE, to=Phase.DESIGN)
    with pytest.raises(ValueError, match="is not in expected phase"):
        await projects.transition(uuid4(), expected=Phase.INTAKE, to=Phase.DESIGN)

    assert len(projects.transition_drafts) == 1


async def test_a_cycle_past_the_bound_changes_nothing(tmp_path: Path) -> None:
    projects = InMemoryProjectRepository()
    record = await _project(projects, tmp_path)

    with pytest.raises(ValueError, match="max_cycles"):
        await projects.transition(
            record.project_id, expected=Phase.INTAKE, to=Phase.DESIGN, cycle=7
        )

    assert await projects.get(record.project_id) == record
    assert projects.transition_drafts == []


async def test_transition_to_done_notifies_run_completed(tmp_path: Path) -> None:
    sink = RecordingNotificationSink()
    projects = InMemoryProjectRepository(notifications=sink)
    record = await _project(projects, tmp_path)

    await projects.transition(record.project_id, expected=Phase.INTAKE, to=Phase.DESIGN)
    await projects.transition(record.project_id, expected=Phase.DESIGN, to=Phase.DONE)

    assert [(n.kind, n.title, n.message) for n in sink.sent] == [
        ("phase_transitioned", "Phase Transitioned", "Project entered design"),
        ("run_completed", "Run Completed", "Project completed in cycle 1"),
    ]
    assert sink.sent[1].payload == {"from": "design", "to": "done", "cycle": 1}
    assert sink.sent[1].config == record.config
    assert projects.calls == ["create", "transition", "transition"]


async def test_a_wired_ledger_receives_the_draft(tmp_path: Path) -> None:
    received = []

    class Ledger:
        async def append(self, draft):
            received.append(draft)

    projects = InMemoryProjectRepository(ledger=Ledger())
    record = await _project(projects, tmp_path)

    await projects.transition(record.project_id, expected=Phase.INTAKE, to=Phase.DESIGN)

    assert [d.project_id for d in received] == [record.project_id]
    assert projects.transition_drafts == []


def test_postgres_repository_satisfies_the_port() -> None:
    assert isinstance(PostgresProjectRepository(object()), ProjectRepositoryInterface)
