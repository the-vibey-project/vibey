# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The fleet ledger project against a migrated database, as the application role (#646)."""

from datetime import UTC, datetime
from uuid import UUID

from tests.infrastructure.db.migrated_database import MigratedDatabase
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.measurement_scope import MeasurementScope
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.delivery_correlation import DeliveryCorrelation
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.fleet_ledger_project import FleetLedgerProject
from vibey.infrastructure.engine.repositories.postgres_ledger_repository import (
    PostgresLedgerRepository,
)
from vibey.infrastructure.engine.repositories.postgres_project_repository import (
    PostgresProjectRepository,
)

_FLEET = MeasurementScope.FLEET_PROJECT_ID


async def test_ensure_is_idempotent_across_instances(migrated_pool: MigratedDatabase) -> None:
    await FleetLedgerProject(migrated_pool, project_id=_FLEET).ensure()
    await FleetLedgerProject(migrated_pool, project_id=_FLEET).ensure()

    assert await migrated_pool.fetchval("SELECT count(*) FROM project") == 1


async def test_get_latest_never_returns_the_fleet(
    migrated_pool: MigratedDatabase, project_id: UUID
) -> None:
    await FleetLedgerProject(migrated_pool, project_id=_FLEET).ensure()

    latest = await PostgresProjectRepository(migrated_pool, orm=migrated_pool).get_latest()

    assert latest is not None
    assert latest.project_id == project_id


async def test_get_latest_is_none_when_only_the_fleet_exists(
    migrated_pool: MigratedDatabase,
) -> None:
    await FleetLedgerProject(migrated_pool, project_id=_FLEET).ensure()

    assert await PostgresProjectRepository(migrated_pool, orm=migrated_pool).get_latest() is None


async def test_the_fleet_accepts_ledger_events(migrated_pool: MigratedDatabase) -> None:
    await FleetLedgerProject(migrated_pool, project_id=_FLEET).ensure()
    payload: dict[str, object] = {"n": 1}

    event = await PostgresLedgerRepository(migrated_pool).append(
        LedgerEventDraft(
            project_id=_FLEET,
            cycle=1,
            phase=Phase.DONE,
            kind=EventKind.MEASUREMENT_RECORDED,
            engine_id=None,
            job_id=None,
            causation_id=None,
            correlation_id=DeliveryCorrelation().for_project(_FLEET).value,
            provenance=Provenance.TRUSTED,
            produced_at=datetime(2026, 12, 1, tzinfo=UTC),
            payload=payload,
            digest=Ledger.digest_event(payload),
        )
    )

    assert (event.project_id, event.seq) == (_FLEET, 1)
