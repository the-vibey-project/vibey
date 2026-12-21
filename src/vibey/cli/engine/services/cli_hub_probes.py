# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
from typing import TYPE_CHECKING
from uuid import UUID

from vibey.application.engine.models.hub_service_interface_support import HubDocument
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.cli.engine.services.interfaces.cli_hub_probes_interface import CliHubProbesInterface
from vibey.cli.engine.services.interfaces.loops_command_interface import LoopsCommandInterface
from vibey.cli.engine.services.interfaces.loops_presenter_interface import LoopsPresenterInterface
from vibey.cli.engine.services.interfaces.status_presenter_interface import StatusPresenterInterface
from vibey.cli.engine.services.loops import Loops
from vibey.cli.engine.services.status_presenter import StatusPresenter
from vibey.infrastructure.engine.controllers.exposure_support import ExposureSupport
from vibey.infrastructure.engine.models.hub_settings import HubSettings
from vibey.infrastructure.engine.repositories.local_token_store import LocalTokenStore
from vibey.infrastructure.engine.repositories.postgres_engine_health_repository import (
    PostgresEngineHealthRepository,
)
from vibey.infrastructure.engine.services.interfaces.hub_exposure_check_interface import (
    HubExposureCheckInterface,
)
from vibey.infrastructure.engine.services.interfaces.lane_scanner_interface import (
    LaneScannerInterface,
)
from vibey.tui.engine.controllers.dashboard import Dashboard

if TYPE_CHECKING:
    pass


class CliHubProbes(CliHubProbesInterface):
    """The reads composed above the application layer: status through the TUI's
    dashboard read, loops through `vibey loops`, lanes and the hub's own checks.

    Declared by `HubProbesInterface` (application/hub/interfaces)."""

    def __init__(
        self,
        *,
        resources: AppResources,
        settings: HubSettings,
        store: LocalTokenStore,
        lanes: LaneScannerInterface,
        loops: LoopsCommandInterface = Loops.loops(),
        loops_presenter: LoopsPresenterInterface = Loops.loops_presenter(),
        status: StatusPresenterInterface = StatusPresenter.status_presenter(),
        exposure: HubExposureCheckInterface = ExposureSupport.hub_exposure(),
    ) -> None:
        self._resources = resources
        self._settings = settings
        self._store = store
        self._lanes = lanes
        self._loops = loops
        self._loops_presenter = loops_presenter
        self._status = status
        self._exposure = exposure

    async def status(self, project_id: UUID) -> HubDocument:
        resources = self._resources
        state = await Dashboard.fetch_dashboard_state(
            projects=resources.projects,
            jobs=resources.jobs,
            health=PostgresEngineHealthRepository(resources.ledger._pool),
            ledger=resources.ledger,
            project_id=project_id,
        )
        return self._status.document(state)

    def loops(self) -> HubDocument:
        return json.loads(self._loops_presenter.json(self._loops.report()))

    def lanes(self) -> HubDocument:
        return {"lanes": self._lanes.lanes()}

    def lane_tail(self, events_path: str, after: int) -> HubDocument:
        return self._lanes.tail(events_path, after)

    async def doctor(self) -> HubDocument:
        from vibey.cli.engine.services.serve import Serve

        database = await self.ready()
        exposure = self._exposure.run(self._settings, self._store)
        return {
            "scope": Serve.DOCTOR_SCOPE,
            "checks": [
                {
                    "name": "database",
                    "mark": "PASS" if database else "FAIL",
                    "detail": "the database answers"
                    if database
                    else "the database does not answer",
                },
                {"name": "hub-exposure", "mark": exposure.mark, "detail": exposure.detail},
            ],
        }

    async def ready(self) -> bool:
        """True when the database answers a read."""
        try:
            await self._resources.projects.get_latest()
        except Exception:  # noqa: BLE001 - any failure to read is "not ready", said as such
            return False
        return True
