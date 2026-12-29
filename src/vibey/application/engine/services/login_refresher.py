# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Keeping a paid engine's login fresh while a worker runs, in either invocation mode."""

from collections.abc import Mapping
from datetime import datetime, timedelta
from uuid import UUID

from vibey.application.engine.services.bounded_preflight import BoundedPreflight
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.engine_adapter_interface import (
    EngineAdapterInterface,
)
from vibey.application.engine.services.interfaces.engine_health_service_interface import (
    EngineHealthServiceInterface,
)
from vibey.application.engine.services.interfaces.login_refresher_interface import (
    LoginRefresherInterface,
)
from vibey.domain.engine.models.engine_id import EngineId


class LoginRefresher(LoginRefresherInterface):
    """A paid engine's login is otherwise checked only at worker startup, and the selector
    stops trusting it after ``AUTH_TTL`` -- so a worker up for a day stopped selecting every
    paid engine and deferred engine work every five minutes, forever, saying nothing.
    Selection rechecks a login past half its life, and an engine whose check keeps failing is
    asked at most once per interval. Local engines are preflighted by their provider."""

    def __init__(
        self,
        *,
        health: EngineHealthServiceInterface,
        adapters: Mapping[EngineId, EngineAdapterInterface],
        pool: frozenset[EngineId],
        local_engines: tuple[EngineId, ...],
        clock: ClockInterface,
        refresh_after: timedelta,
        recheck_every: timedelta,
        preflight_timeout: float,
    ) -> None:
        self._health = health
        self._adapters = adapters
        self._pool = pool
        self._local_engines = local_engines
        self._clock = clock
        self._refresh_after = refresh_after
        self._recheck_every = recheck_every
        self._preflight_timeout = preflight_timeout
        self._checked_at: dict[tuple[UUID, EngineId], datetime] = {}

    def forget(self, project_id: UUID) -> None:
        """Drops the project's throttle, so the next selection checks again: a person has
        just been asked to fix a login, and their answer must not wait out the interval."""
        for key in [key for key in self._checked_at if key[0] == project_id]:
            del self._checked_at[key]

    async def refresh(self, project_id: UUID) -> None:
        now = self._clock.now()
        for record in await self._health.list_for_project(project_id):
            engine_id = record.engine_id
            if (
                not isinstance(engine_id, EngineId)
                or engine_id not in self._pool
                or engine_id in self._local_engines
            ):
                continue
            if record.auth_ok_at is not None and now - record.auth_ok_at < self._refresh_after:
                continue
            checked = self._checked_at.get((project_id, engine_id))
            if checked is not None and now - checked < self._recheck_every:
                continue
            self._checked_at[(project_id, engine_id)] = now
            # record_preflight, not update_from_preflight: a login check refreshes the
            # login and never grants or revokes conformance, which is doctor's.
            preflight = await BoundedPreflight.bounded_preflight(
                self._adapters[engine_id], timeout=self._preflight_timeout
            )
            await self._health.record_preflight(project_id, engine_id, preflight)
