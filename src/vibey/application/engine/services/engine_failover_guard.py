# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What an active engine failover requires of selection (ADR-0070).

While a failover is active the project's jobs run on its target at the failover's effort
(`EngineFailoverDecision.requirement`: the target's effort, the exhausted engine
excluded). This class answers that for the selecting provider from the same records the
service writes. Whether the target is actually in the worker's pool, and whether it can
take the job right now, is the provider's to check -- it owns the pool and the health
rows -- so that a failover never strands a project.
"""

from uuid import UUID

from vibey.application.engine.contracts.failover_restriction import FailoverRestriction
from vibey.application.engine.services.interfaces.engine_failover_guard_interface import (
    EngineFailoverGuardInterface,
)
from vibey.application.engine.services.interfaces.engine_failover_service_interface import (
    EngineFailoverServiceInterface,
)
from vibey.domain.engine.models.failover_settings import FailoverSettings
from vibey.domain.engine.services.engine import Engine


class EngineFailoverGuard(EngineFailoverGuardInterface):
    """Declared by `interfaces/engine_failover_coordinator_interface.py`."""

    def __init__(
        self, *, service: EngineFailoverServiceInterface, settings: FailoverSettings
    ) -> None:
        self._service = service
        self._settings = settings

    async def restriction(self, project_id: UUID) -> FailoverRestriction | None:
        if not self._settings.enabled:
            return None
        target = Engine.engine_id_parser().known(self._settings.target_engine)
        if target is None:
            return None
        if not (await self._service.status(project_id)).active:
            return None
        return FailoverRestriction(target=target, effort=self._settings.target_effort)
