# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Wires the surface lanes into one process (ADR-0047 §12, sub-doctrine 8.f).

A caller process gets one lane client; a lane host owns its surface's adapter, its broker
connection and its lease, and nothing else does.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from contextlib import suppress
from typing import TYPE_CHECKING

from vibey.bootstrap.engine.services.interfaces.surface_composition_interface import (
    SurfaceCompositionInterface,
)
from vibey.domain.engine.models.bus_config import BusConfig
from vibey.domain.engine.models.idempotency_class import IdempotencyClass
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surface_transport_not_configured import (
    SurfaceTransportNotConfigured,
)
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.domain.engine.services.lane_capacity_tuning import LaneCapacityTuning
from vibey.domain.engine.services.surface_catalogue import SurfaceCatalogue
from vibey.domain.engine.services.surface_queue_names import SurfaceQueueNames
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.amqp_client import AmqpClient
from vibey.infrastructure.bootstrap.services.amqp_leases import AmqpLeases
from vibey.infrastructure.engine.repositories.fleet_ledger_project import FleetLedgerProject
from vibey.infrastructure.engine.services.cache_lane_handler import CacheLaneHandler
from vibey.infrastructure.engine.services.direct_surface_factory import DirectSurfaceFactory
from vibey.infrastructure.engine.services.lane_capacity_recorder import LaneCapacityRecorder
from vibey.infrastructure.engine.services.pipelined_redis_cache import PipelinedRedisCache
from vibey.infrastructure.engine.services.surface_caller_scope import SurfaceCallerScope
from vibey.infrastructure.engine.services.surface_dead_letter_reconciler import (
    SurfaceDeadLetterReconciler,
)
from vibey.infrastructure.engine.services.surface_guarded_executor import SurfaceGuardedExecutor
from vibey.infrastructure.engine.services.surface_lane_client import SurfaceLaneClient
from vibey.infrastructure.engine.services.surface_lane_host import SurfaceLaneHost
from vibey.infrastructure.engine.services.surface_lane_meter import SurfaceLaneMeter
from vibey.infrastructure.engine.services.surface_lane_topology import SurfaceLaneTopology
from vibey.infrastructure.engine.services.surface_ledger_recorder import SurfaceLedgerRecorder
from vibey.infrastructure.engine.services.surface_operation_handler import (
    SurfaceOperationHandler,
)
from vibey.infrastructure.engine.services.surface_reply_router import SurfaceReplyRouter
from vibey.infrastructure.engine.services.surface_request_dispatcher import (
    SurfaceRequestDispatcher,
)
from vibey.infrastructure.engine.services.surface_requeuer import SurfaceRequeuer
from vibey.infrastructure.engine.services.surface_transport_selector import (
    SurfaceTransportSelector,
)

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.bus_port_interface import BusPortInterface
    from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
    from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
    from vibey.bootstrap.engine.services.interfaces.surface_lane_resources_interface import (
        SurfaceLaneResourcesInterface,
    )
    from vibey.domain.engine.models.vibey_config import VibeyConfig
    from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
        AmqpClientInterface,
    )
    from vibey.infrastructure.bootstrap.services.interfaces.amqp_leases_interface import (
        AmqpLeasesInterface,
    )
    from vibey.infrastructure.engine.models.selected_surfaces import SelectedSurfaces
    from vibey.infrastructure.engine.services.interfaces.direct_surface_factory_interface import (
        DirectSurfaceFactoryInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.surface_caller_scope_interface import (
        SurfaceCallerScopeInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.surface_lane_client_interface import (
        SurfaceLaneClientInterface,
    )


class SurfaceComposition(SurfaceCompositionInterface):
    def __init__(
        self,
        *,
        config: VibeyConfig | None,
        environ: Mapping[str, str],
        clock: ClockInterface,
        logger: LoggerInterface,
        amqp_factory: Callable[[AmqpSettings], AmqpClientInterface] = AmqpClient,
        leases_factory: Callable[[AmqpSettings], AmqpLeasesInterface] = AmqpLeases,
        direct: DirectSurfaceFactoryInterface | None = None,
        caller: SurfaceCallerScopeInterface | None = None,
    ) -> None:
        self._config = config
        # With no configuration resolved, the environment can still opt out of the lanes.
        self._settings = (
            config.surfaces
            if config is not None
            else SurfacesConfig(
                transport=environ.get("VIBEY_SURFACES_TRANSPORT") or SurfacesConfig().transport
            )
        )
        bus = BusConfig() if config is None else config.bus
        # The environment wins over the file, as it does wherever the bus is resolved.
        self._amqp_url = environ.get("VIBEY_BUS_AMQP_URL") or bus.amqp_url
        self._names = SurfaceQueueNames(environ.get("VIBEY_BUS_PREFIX") or bus.prefix)
        self._clock = clock
        self._logger = logger
        self._amqp_factory = amqp_factory
        self._leases_factory = leases_factory
        self._direct = DirectSurfaceFactory(config) if direct is None else direct
        self._caller = (
            SurfaceCallerScope(process=SurfaceCallerScope.default_process())
            if caller is None
            else caller
        )
        self._catalogue = SurfaceCatalogue()
        self._client: SurfaceLaneClient | None = None
        self._closers: list[Callable[[], Awaitable[None]]] = []

    @property
    def caller(self) -> SurfaceCallerScopeInterface:
        return self._caller

    def lane_client(self) -> SurfaceLaneClientInterface:
        if self._client is None:
            amqp = self._amqp("vibey.surfaces.client")
            self._client = SurfaceLaneClient(
                client=amqp,
                topology=SurfaceLaneTopology(amqp, self._names, self._settings),
                router=SurfaceReplyRouter(amqp, logger=self._logger),
                names=self._names,
                settings=self._settings,
                clock=self._clock,
                caller=self._caller,
            )
            # Closed before the connection it consumes its replies on.
            self._closers.insert(0, self._client.close)
        return self._client

    def select(self, bus: BusPortInterface) -> SelectedSurfaces:
        return SurfaceTransportSelector(
            settings=self._settings,
            direct=self._direct,
            bus=bus,
            amqp_url=self._amqp_url,
            lane_client=self.lane_client,
            logger=self._logger,
        ).select()

    def host(
        self, surface: SurfaceName, resources: SurfaceLaneResourcesInterface
    ) -> SurfaceLaneHost:
        settings = self._settings
        instance = f"{self._caller.process}/{surface.value}"
        amqp = self._amqp(f"vibey.surface.{surface.value}")
        leases = self._leases_factory(self._amqp_settings(f"vibey.surface.{surface.value}"))
        self._closers.append(leases.close)

        cache: CacheLaneHandler | None = None
        cache_url = None if self._config is None else self._config.cache.url
        handler: CacheLaneHandler | SurfaceOperationHandler
        if surface is SurfaceName.CACHE and cache_url:
            pipelined = PipelinedRedisCache(url=cache_url, timeout=settings.adapter_timeout_seconds)
            self._closers.append(pipelined.close)
            handler = cache = CacheLaneHandler(
                cache=pipelined, settings=settings, clock=self._clock
            )
            backend = type(pipelined).__name__
        else:
            handler = SurfaceOperationHandler(
                adapter=self._direct.build(surface), settings=settings, clock=self._clock
            )
            backend = self._direct.backend_name(surface)

        guarded = None
        if any(
            spec.idempotency is IdempotencyClass.GUARDED
            for spec in self._catalogue.for_surface(surface)
        ):
            guarded = SurfaceGuardedExecutor(
                operations=resources.surface_operations, handler=handler, instance=instance
            )
        recorder = SurfaceLedgerRecorder(
            ledger=resources.ledger,
            projects=resources.projects,
            clock=self._clock,
            logger=self._logger,
        )
        meter = SurfaceLaneMeter(
            surface=surface,
            instance=instance,
            logger=self._logger,
            clock=self._clock,
            reads=frozenset(
                spec.operation for spec in self._catalogue.for_surface(surface) if spec.is_read
            ),
        )
        return SurfaceLaneHost(
            surface=surface,
            client=amqp,
            leases=leases,
            topology=SurfaceLaneTopology(amqp, self._names, settings),
            names=self._names,
            dispatcher=SurfaceRequestDispatcher(
                surface=surface,
                client=amqp,
                names=self._names,
                executor=handler,
                guarded=guarded,
                recorder=recorder,
                meter=meter,
                clock=self._clock,
                logger=self._logger,
                instance=instance,
                backend=backend,
                started_at=self._clock.now(),
            ),
            reconciler=SurfaceDeadLetterReconciler(
                surface=surface,
                client=amqp,
                names=self._names,
                dead_letters=resources.surface_dead_letters,
                operations=resources.surface_operations,
                recorder=recorder,
                settings=settings,
                clock=self._clock,
                logger=self._logger,
                instance=instance,
            ),
            meter=meter,
            settings=settings,
            logger=self._logger,
            backend=backend,
            instance=instance,
            cache=cache,
            capacity=LaneCapacityTuning(),
            capacity_recorder=LaneCapacityRecorder(
                resources.ledger,
                FleetLedgerProject(resources.orm, project_id=resources.measure.fleet_project_id),
                clock=self._clock,
            ),
        )

    def requeuer(self, resources: SurfaceLaneResourcesInterface) -> SurfaceRequeuer:
        amqp = self._amqp("vibey.surfaces.client")
        return SurfaceRequeuer(
            dead_letters=resources.surface_dead_letters,
            client=amqp,
            topology=SurfaceLaneTopology(amqp, self._names, self._settings),
            names=self._names,
            settings=self._settings,
            recorder=SurfaceLedgerRecorder(
                ledger=resources.ledger,
                projects=resources.projects,
                clock=self._clock,
                logger=self._logger,
            ),
            clock=self._clock,
        )

    async def aclose(self) -> None:
        closers, self._closers = self._closers, []
        self._client = None
        for close in closers:
            # Shutting down: one connection that will not close must not keep the others open.
            with suppress(Exception):
                await close()

    def _amqp(self, connection_name: str) -> AmqpClientInterface:
        client = self._amqp_factory(self._amqp_settings(connection_name))
        self._closers.append(client.close)
        return client

    def _amqp_settings(self, connection_name: str) -> AmqpSettings:
        if self._amqp_url is None or not self._amqp_url.strip():
            raise SurfaceTransportNotConfigured()
        return AmqpSettings(url=self._amqp_url, connection_name=connection_name)
