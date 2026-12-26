# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Contract test: InMemoryProjectRepository behaves like PostgresProjectRepository."""

from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import pytest

from tests.contracts.conftest import backends
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.system import FakeClock
from tests.infrastructure.db.migrated_database import MigratedDatabase
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.services.interfaces.project_repository_interface import (
    ProjectRepositoryInterface,
)
from vibey.domain.engine.models.checkout_held import CheckoutHeld
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.measurement_scope import MeasurementScope
from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.engine.repositories.fleet_ledger_project import FleetLedgerProject
from vibey.infrastructure.engine.repositories.postgres_ledger_repository import (
    PostgresLedgerRepository,
)
from vibey.infrastructure.engine.repositories.postgres_project_repository import (
    PostgresProjectRepository,
)


@pytest.fixture(params=backends())
def repo(request: pytest.FixtureRequest) -> ProjectRepositoryInterface:
    if request.param == "memory":
        return InMemoryProjectRepository()
    return PostgresProjectRepository(
        request.getfixturevalue("migrated_pool"), orm=request.getfixturevalue("migrated_pool")
    )


async def test_a_new_project_round_trips(repo: ProjectRepositoryInterface, tmp_path: Path) -> None:
    record = await repo.create("p", tmp_path, max_cycles=5, config={"a": (1,)})

    assert (record.phase, record.cycle, record.config) == (Phase.INTAKE, 1, {"a": [1]})
    assert await repo.get(record.project_id) == record
    assert await repo.get(uuid4()) is None
    assert await repo.get_latest() == record
    assert await repo.list_all() == (record,)


async def test_a_live_checkout_is_refused_and_an_abandoned_one_is_free(
    repo: ProjectRepositoryInterface, tmp_path: Path
) -> None:
    holder = await repo.create("p", tmp_path, max_cycles=5, config={})

    with pytest.raises(CheckoutHeld) as refused:
        await repo.create("q", tmp_path, max_cycles=5, config={})
    await repo.transition(holder.project_id, expected=Phase.INTAKE, to=Phase.ABANDONED)
    again = await repo.create("q", tmp_path, max_cycles=5, config={})

    assert (refused.value.holder_id, refused.value.holder_phase) == (holder.project_id, "intake")
    assert again.project_id != holder.project_id


async def test_transition_compare_and_sets(
    repo: ProjectRepositoryInterface, tmp_path: Path
) -> None:
    record = await repo.create("p", tmp_path, max_cycles=5, config={})

    moved = await repo.transition(
        record.project_id, expected=Phase.INTAKE, to=Phase.DESIGN, cycle=6
    )

    assert (moved.phase, moved.cycle) == (Phase.DESIGN, 6)
    with pytest.raises(ValueError, match="is not in expected phase 'intake'"):
        await repo.transition(record.project_id, expected=Phase.INTAKE, to=Phase.BUILD)
    assert await repo.get(record.project_id) == moved


async def test_a_replayed_move_returns_the_project_as_it_stands(
    repo: ProjectRepositoryInterface, tmp_path: Path
) -> None:
    """Every job is idempotent under replay (#1888): already in `to` is the move done."""
    record = await repo.create("p", tmp_path, max_cycles=5, config={})
    moved = await repo.transition(
        record.project_id, expected=Phase.INTAKE, to=Phase.DESIGN, cycle=2
    )

    for cycle in (None, 2):
        replayed = await repo.transition(
            record.project_id, expected=Phase.INTAKE, to=Phase.DESIGN, cycle=cycle
        )
        assert replayed == moved
    with pytest.raises(ValueError, match="expected phase"):
        await repo.transition(record.project_id, expected=Phase.INTAKE, to=Phase.DESIGN, cycle=3)
    assert await repo.get(record.project_id) == moved


async def test_an_unknown_project_cannot_be_moved(repo: ProjectRepositoryInterface) -> None:
    with pytest.raises(ValueError, match="expected phase"):
        await repo.transition(uuid4(), expected=Phase.INTAKE, to=Phase.DESIGN)


async def test_create_starts_at_intake_and_the_latest_is_the_newest(
    database: MigratedDatabase | None, tmp_path: Path
) -> None:
    # PostgreSQL's clock moves by itself; the fake's stands still until told.
    clock = FakeClock()
    repo: ProjectRepositoryInterface = (
        InMemoryProjectRepository(clock=clock)
        if database is None
        else PostgresProjectRepository(database, orm=database)
    )
    assert await repo.get_latest() is None
    old = await repo.create("p", tmp_path / "a" / "..", max_cycles=5, config={})
    clock.advance(timedelta(seconds=1))
    new = await repo.create("q", tmp_path / "b", max_cycles=5, config={})

    assert (old.phase, old.cycle, old.max_cycles) == (Phase.INTAKE, 1, 5)
    assert old.repo_path == tmp_path.resolve()
    assert old.created_at == old.updated_at
    assert await repo.get_latest() == new
    assert await repo.list_all() == (new, old)


async def test_a_move_is_ledgered_once_and_a_replay_appends_nothing(
    database: MigratedDatabase | None, tmp_path: Path
) -> None:
    if database is None:
        ledger: object = InMemoryLedgerRepository(None)
        repo: ProjectRepositoryInterface = InMemoryProjectRepository(ledger=ledger)  # type: ignore[arg-type]
    else:
        ledger = PostgresLedgerRepository(database)
        repo = PostgresProjectRepository(database, orm=database)
    record = await repo.create("p", tmp_path, max_cycles=5, config={})

    await repo.transition(record.project_id, expected=Phase.INTAKE, to=Phase.DESIGN)
    await repo.transition(record.project_id, expected=Phase.INTAKE, to=Phase.DESIGN)

    events = await ledger.all_for_project(record.project_id)  # type: ignore[attr-defined]
    assert [event.kind for event in events] == [EventKind.PHASE_TRANSITIONED]


async def test_the_fleet_ledger_project_is_never_the_latest(
    database: MigratedDatabase | None, tmp_path: Path
) -> None:
    """The row that holds fleet-wide measurements is listed, but is nobody's "latest" (#646)."""
    fleet_id = MeasurementScope.FLEET_PROJECT_ID
    repo: ProjectRepositoryInterface
    if database is None:
        now = FakeClock().now()
        repo = InMemoryProjectRepository(
            stored=[
                ProjectRecord(
                    project_id=fleet_id,
                    name=FleetLedgerProject.NAME,
                    repo_path=Path(f"{FleetLedgerProject.REPO_PATH_PREFIX}{fleet_id}"),
                    phase=Phase.DONE,
                    cycle=1,
                    max_cycles=10,
                    config={},
                    created_at=now,
                    updated_at=now,
                )
            ]
        )
    else:
        await FleetLedgerProject(database, project_id=fleet_id).ensure()
        repo = PostgresProjectRepository(database, orm=database)

    assert await repo.get_latest() is None
    real = await repo.create("p", tmp_path, max_cycles=5, config={})
    assert await repo.get_latest() == real
    assert len(await repo.list_all()) == 2
