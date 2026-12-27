# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Compose a corpus refresh from a dump file on this machine (#226, ADR-0141)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from pathlib import Path
from uuid import UUID

from vibey.application.engine.services.corpus_meter import CorpusMeter
from vibey.application.engine.services.corpus_refresher import CorpusRefresher
from vibey.application.engine.services.interfaces.corpus_refresher_interface import (
    CorpusRefresherInterface,
)
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.bootstrap.engine.services.interfaces.corpus_refresh_composition_interface import (
    CorpusRefreshCompositionInterface,
)
from vibey.infrastructure.engine.repositories.fleet_ledger_project import FleetLedgerProject
from vibey.infrastructure.engine.repositories.interfaces.fleet_ledger_project_interface import (
    FleetLedgerProjectInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.ledger_corpus_refresh_record import (
    LedgerCorpusRefreshRecord,
)
from vibey.infrastructure.engine.repositories.local_dump_corpus import LocalDumpCorpus
from vibey.infrastructure.engine.services.corpus_location import CorpusLocation
from vibey.infrastructure.engine.services.interfaces.disk_fit_check_interface import (
    DiskFitCheckInterface,
)
from vibey.infrastructure.engine.services.local_dump_source import LocalDumpSource


class CorpusRefreshComposition(CorpusRefreshCompositionInterface):
    """Declared by `CorpusRefreshCompositionInterface`."""

    def __init__(
        self,
        fleet: Callable[[PostgresOrmInterface, UUID], FleetLedgerProjectInterface] | None = None,
    ) -> None:
        self._fleet = fleet or self._fleet_project

    @staticmethod
    def _fleet_project(orm: PostgresOrmInterface, project_id: UUID) -> FleetLedgerProject:
        return FleetLedgerProject(orm, project_id=project_id)

    def refresher(
        self,
        resources: AppResources,
        *,
        dump: Path,
        dumped_on: date,
        index: str,
        disk: DiskFitCheckInterface,
    ) -> CorpusRefresherInterface:
        measurements = resources.measurements
        if measurements is None:
            raise ValueError("this vibey composed no measurement port")
        fleet = self._fleet(resources.orm, resources.measure.fleet_project_id)
        return CorpusRefresher(
            LocalDumpSource(dump, dumped_on),
            LocalDumpCorpus(CorpusLocation().index(index, disk), dump),
            LedgerCorpusRefreshRecord(
                resources.ledger, resources.ledger_search, fleet, resources.clock
            ),
            CorpusMeter(measurements, resources.clock),
        )
