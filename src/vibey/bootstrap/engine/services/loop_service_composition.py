# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""One loop-service process, composed in one place (ADR-0046 section 11, sub-doctrine 8.c,
issue #608). It composes a router, seat hosts and their consumers, never a job repository."""

from __future__ import annotations

import functools
from collections.abc import Callable, Mapping, Sequence
from datetime import timedelta
from pathlib import Path

from platformdirs import user_state_path

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.bootstrap.engine.services.interfaces.loop_service_composition_interface import (
    LoopServiceCompositionInterface,
)
from vibey.bootstrap.engine.services.loop_client_composition import LoopClientComposition
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.domain.engine.services.engine import Engine
from vibey.domain.engine.services.engine_loop import EngineLoop
from vibey.domain.engine.services.loop_config import LoopConfig
from vibey.domain.engine.services.residency_policy import ResidencyPolicy
from vibey.domain.engine.services.residency_schedule import ResidencySchedule
from vibey.domain.engine.services.run_args_policy import RunArgsPolicy
from vibey.domain.engine.services.run_protocol_codec import RunProtocolCodec
from vibey.domain.engine.services.run_queue_names import RunQueueNames
from vibey.domain.engine.services.seat_chooser import SeatChooser
from vibey.domain.engine.services.seat_slug import SeatSlug
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.amqp_client import AmqpClient
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.engine.controllers.running_hub import RunningHub
from vibey.infrastructure.engine.models.engine_invocation_settings import EngineInvocationSettings
from vibey.infrastructure.engine.models.loop_service_not_configured import (
    LoopServiceNotConfigured,
)
from vibey.infrastructure.engine.models.loop_service_role import LoopServiceRole
from vibey.infrastructure.engine.repositories.loop_cursor_store import LoopCursorStore
from vibey.infrastructure.engine.repositories.loop_measurement_log import LoopMeasurementLog
from vibey.infrastructure.engine.repositories.route_store import RouteStore
from vibey.infrastructure.engine.repositories.run_result_store import RunResultStore
from vibey.infrastructure.engine.services.asyncio_process_spawner import AsyncioProcessSpawner
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.control_consumer import ControlConsumer
from vibey.infrastructure.engine.services.dead_letter_replier import DeadLetterReplier
from vibey.infrastructure.engine.services.executable_locator import ExecutableLocator
from vibey.infrastructure.engine.services.harness_routing_environment import (
    HarnessRoutingEnvironment,
)
from vibey.infrastructure.engine.services.interfaces.asyncio_process_spawner_interface import (
    AsyncioProcessSpawnerInterface,
)
from vibey.infrastructure.engine.services.interfaces.executable_locator_interface import (
    ExecutableLocatorInterface,
)
from vibey.infrastructure.engine.services.interfaces.loop_run_web_interface import (
    LoopRunWebInterface,
)
from vibey.infrastructure.engine.services.interfaces.model_runtime_interface import (
    ModelRuntimeInterface,
)
from vibey.infrastructure.engine.services.local_run_executor import LocalRunExecutor
from vibey.infrastructure.engine.services.loop_client import LoopClient
from vibey.infrastructure.engine.services.loop_router import LoopRouter
from vibey.infrastructure.engine.services.loop_run_profiles import LoopRunProfiles
from vibey.infrastructure.engine.services.loop_run_web import LoopRunWeb
from vibey.infrastructure.engine.services.loop_service_process import LoopServiceProcess
from vibey.infrastructure.engine.services.model_runtime import ModelRuntime
from vibey.infrastructure.engine.services.ollama_chat import OllamaChat
from vibey.infrastructure.engine.services.probe_cache import ProbeCache
from vibey.infrastructure.engine.services.probe_consumer import ProbeConsumer
from vibey.infrastructure.engine.services.process_reaper import ProcessReaper
from vibey.infrastructure.engine.services.resident_seat_scheduler import ResidentSeatScheduler
from vibey.infrastructure.engine.services.seat_backlog import SeatBacklog
from vibey.infrastructure.engine.services.seat_host import SeatHost
from vibey.infrastructure.engine.services.test_harness_settings import TestHarnessSettings


class LoopServiceComposition(LoopServiceCompositionInterface):
    """Builds one process from `[loop_services]` and the command line's role."""

    CONNECTION_NAME = "vibey.loop.service"

    MEASUREMENTS = "measurements.jsonl"

    def __init__(
        self,
        *,
        config: VibeyConfig,
        environ: Mapping[str, str],
        clock: ClockInterface,
        instance: str,
        amqp_factory: Callable[[AmqpSettings], AmqpClientInterface] = AmqpClient,
        runtime_factory: Callable[..., ModelRuntimeInterface] = ModelRuntime,
        spawner: AsyncioProcessSpawnerInterface | None = None,
        locator: ExecutableLocatorInterface | None = None,
        logger: LoggerInterface | None = None,
        web: LoopRunWebInterface | None = None,
    ) -> None:
        self._config = config
        self._environ = environ
        self._clock = clock
        self._instance = instance
        self._amqp_factory = amqp_factory
        self._runtime_factory = runtime_factory
        self._spawner = spawner or AsyncioProcessSpawner()
        self._locator = locator or ExecutableLocator()
        self._logger = logger
        self._web = web
        self._amqp: AmqpClientInterface | None = None
        self._client: LoopClient | None = None

    @staticmethod
    def state_dir(configured: str, loop_id: Loop) -> Path:
        """Where one loop keeps its routes, cursors and measurements."""
        if configured:
            return Path(configured)
        return user_state_path("vibey") / "loop_services" / loop_id.value

    @staticmethod
    def run_web() -> LoopRunWebInterface:
        """This computer's running hub and run snapshots, the two a web grant is checked
        against: the person's own configuration, as the worker reads it."""
        person = BootstrapSupport.acp_user_config()
        return LoopRunWeb(
            hub=RunningHub(BootstrapSupport.acp_state_dir(person)),
            snapshots=BootstrapSupport.loops_marketplace_store(person).snapshots,
        )

    def grace_seconds(self, loop_id: Loop) -> float:
        loop_services = EngineInvocationSettings.from_sources(
            self._config, self._environ
        ).loop_services
        return float(loop_services.for_loop(loop_id).supersede_grace_seconds)

    async def build(
        self,
        *,
        loop_id: Loop,
        role: LoopServiceRole,
        seats: Sequence[str],
        capacity: int | None,
    ) -> LoopServiceProcess:
        settings = EngineInvocationSettings.from_sources(self._config, self._environ)
        if settings.amqp_url is None:
            raise LoopServiceNotConfigured()
        loop_config = settings.loop_services.for_loop(loop_id)
        declared = loop_config.effective_models(loop_id)
        hosted = self._hosted_seats(loop_id, role, seats, declared, capacity)

        sovereign = loop_id is Loop.SOVEREIGNLOOP
        # A sovereign seat is named for its model; a paid seat is its adapter's id.
        seat_map = (
            dict(SeatSlug().unique(declared)) if sovereign else {name: name for name in declared}
        )
        amqp = self._amqp = self._amqp_factory(
            AmqpSettings(
                LoopClientComposition.broker_url(settings),
                connection_name=self.CONNECTION_NAME,
            )
        )
        # Now rather than at the first consume: a service that cannot reach its broker
        # must fail at startup.
        await amqp.connect()
        names = RunQueueNames(prefix=settings.prefix)
        codec = RunProtocolCodec()
        state = self.state_dir(settings.loop_services.state_dir, loop_id)
        measurements = LoopMeasurementLog(state / self.MEASUREMENTS, logger=self._logger)
        descriptors = tuple(
            d
            for d in ClaudeloopLocalDescriptors.all_descriptors()
            if Engine.LOOP_BY_TIER[d.tier] is loop_id
        )
        hosts = self._seat_hosts(
            loop_id,
            {slug: name for slug, name in seat_map.items() if name in hosted},
            loop_config,
            settings.loop_services.root,
            {d.engine_id: d.binary for d in descriptors},
            amqp,
            names,
            codec,
            measurements,
            capacity,
        )
        if role is LoopServiceRole.SEAT:
            return LoopServiceProcess(
                role=role,
                router=None,
                dead_letters=None,
                control=None,
                probes=None,
                scheduler=None,
                seats=hosts,
                logger=self._logger,
            )

        backlog = SeatBacklog()
        scheduler = None
        if role is LoopServiceRole.ALL:
            preferred = (
                loop_config.default_model
                if sovereign
                else EngineLoop.DEFAULT_ADAPTER[loop_id].value
            )
            scheduler = ResidentSeatScheduler(
                loop_id=loop_id,
                hosts=hosts,
                models=seat_map,
                default_seat=next(
                    (slug for slug, name in seat_map.items() if name == preferred),
                    next(iter(seat_map)),
                ),
                amqp=amqp,
                names=names,
                runtime=self._runtime_factory(
                    base_url=self._environ.get(OllamaChat.OLLAMA_URL_ENV)
                    or OllamaChat.DEFAULT_OLLAMA_URL
                ),
                schedule=ResidencySchedule(),
                backlog=backlog,
                config=loop_config,
                clock=self._clock,
                measurements=measurements,
                logger=self._logger,
            )
            for host in hosts.values():
                host.set_on_run_finished(scheduler.on_run_finished)

        # The scheduler is what knows which model is resident; a router alone knows none.
        resident_model = functools.partial(self._resident_model, scheduler)
        router = LoopRouter(
            loop_id=loop_id,
            amqp=amqp,
            names=names,
            codec=codec,
            config=loop_config,
            seats=seat_map,
            adapters=frozenset(str(d.engine_id) for d in descriptors),
            default_adapter=EngineLoop.DEFAULT_ADAPTER[loop_id].value,
            routes=RouteStore(state, codec, logger=self._logger),
            cursors=LoopCursorStore(state, logger=self._logger),
            chooser=SeatChooser(),
            residency=ResidencyPolicy(),
            declarations=loop_config.declarations(),
            default_model=loop_config.default_model,
            resident_model=resident_model,
            backlog=backlog,
            measurements=measurements,
            clock=self._clock,
            logger=self._logger,
        )
        client = self._client = LoopClient(
            amqp=amqp, names=names, codec=codec, clock=self._clock, logger=self._logger
        )
        await client.start()
        return LoopServiceProcess(
            role=role,
            router=router,
            # Every declared seat's dead queue, not only the seats this process hosts.
            dead_letters=DeadLetterReplier(
                loop_id=loop_id,
                amqp=amqp,
                names=names,
                codec=codec,
                seats=tuple(seat_map),
                clock=self._clock,
                measurements=measurements,
                logger=self._logger,
            ),
            control=ControlConsumer(
                loop_id=loop_id,
                amqp=amqp,
                names=names,
                codec=codec,
                hosts=hosts,
                logger=self._logger,
            ),
            probes=ProbeConsumer(
                loop_id=loop_id,
                amqp=amqp,
                names=names,
                codec=codec,
                submit=functools.partial(self._submit, client),
                resident_model=resident_model,
                cache=ProbeCache(),
                clock=self._clock,
                measurements=measurements,
                logger=self._logger,
            ),
            scheduler=scheduler,
            seats=hosts,
            logger=self._logger,
        )

    @staticmethod
    def _resident_model(scheduler: ResidentSeatScheduler | None) -> str | None:
        return None if scheduler is None else scheduler.resident_model

    async def _submit(self, client: LoopClient, request: RunRequest) -> RunResult:
        """A probe's own run: it waits for acceptance only until the request's start_by."""
        return await client.submit_and_wait(
            request,
            accept_wait=max(timedelta(), request.start_by - self._clock.now()),
            run_wait=timedelta(seconds=request.deadline_seconds),
        )

    async def aclose(self) -> None:
        client, self._client = self._client, None
        amqp, self._amqp = self._amqp, None
        try:
            if client is not None:
                await client.stop()
        finally:
            if amqp is not None:
                await amqp.close()

    @staticmethod
    def _hosted_seats(
        loop_id: Loop,
        role: LoopServiceRole,
        seats: Sequence[str],
        declared: tuple[str, ...],
        capacity: int | None,
    ) -> tuple[str, ...]:
        """The seats this process hosts, or the usage error, before anything is built."""
        if capacity is not None and capacity < 1:
            raise ValueError("--capacity must be at least 1")
        if role is LoopServiceRole.SEAT:
            if len(seats) != 1:
                raise ValueError("--role seat needs exactly one --seat")
            if seats[0] not in declared:
                raise ValueError(f"{seats[0]} is not a declared seat of {loop_id.value}")
            return tuple(seats)
        if seats:
            raise ValueError("--seat is only valid with --role seat")
        return declared if role is LoopServiceRole.ALL else ()

    def _seat_hosts(
        self,
        loop_id: Loop,
        seats: Mapping[str, str],
        loop_config: LoopConfig,
        root: str,
        binaries: Mapping[EngineId, str],
        amqp: AmqpClientInterface,
        names: RunQueueNames,
        codec: RunProtocolCodec,
        measurements: LoopMeasurementLog,
        capacity: int | None,
    ) -> dict[str, SeatHost]:
        # 8.e: a session run inside a loop service routes its tests the same way. It sits
        # in the base environment, so a seat's own endpoint overlay still wins.
        routing = HarnessRoutingEnvironment(
            TestHarnessSettings.from_sources(self._config, self._environ)
        ).overlay()
        executor = LocalRunExecutor(
            binaries=binaries,
            root=Path(root),
            policy=RunArgsPolicy(),
            spawner=self._spawner,
            locator=self._locator,
            reaper=ProcessReaper(),
            base_environ={**self._environ, **routing},
            # ADR-0139: what a request may name, and where its web grant may be. Read now, so
            # a malformed profile stops the service at start.
            profiles=LoopRunProfiles(
                EngineInvocationSettings.from_sources(
                    self._config, self._environ
                ).loop_services.profiles
            ),
            web=self._web or self.run_web(),
        )
        return {
            seat: SeatHost(
                loop_id=loop_id,
                seat=seat,
                model=name if loop_id is Loop.SOVEREIGNLOOP else None,
                amqp=amqp,
                names=names,
                codec=codec,
                executor=executor,
                results=RunResultStore(codec, logger=self._logger),
                config=loop_config,
                environ=self._environ,
                clock=self._clock,
                instance=self._instance,
                measurements=measurements,
                prefetch=capacity if capacity is not None else loop_config.prefetch_for(name),
                logger=self._logger,
            )
            for seat, name in seats.items()
        }
