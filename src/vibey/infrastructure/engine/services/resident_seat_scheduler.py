# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""ADR-0046 §4's resident schedule: the pure rule, the seat hosts and the model runtime.

A switch cancels the old seat first, waits out a run that slipped in, unloads the old
model, then consumes the new seat, so two models are never loaded at once.
"""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import Mapping

import structlog

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.loop_measurement import LoopMeasurement
from vibey.domain.engine.models.measurement_subject import MeasurementSubject
from vibey.domain.engine.models.residency_bounds import ResidencyBounds
from vibey.domain.engine.models.seat_load import SeatLoad
from vibey.domain.engine.services.interfaces.loop_config_interface import LoopConfigInterface
from vibey.domain.engine.services.interfaces.residency_schedule_interface import (
    ResidencyScheduleInterface,
)
from vibey.domain.engine.services.interfaces.run_queue_names_interface import (
    RunQueueNamesInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.loop_measurement_log_interface import (
    LoopMeasurementLogInterface,
)
from vibey.infrastructure.engine.services.interfaces.measured_residency_bounds_interface import (
    MeasuredResidencyBoundsInterface,
)
from vibey.infrastructure.engine.services.interfaces.model_runtime_interface import (
    ModelRuntimeInterface,
)
from vibey.infrastructure.engine.services.interfaces.resident_seat_scheduler_interface import (
    ResidentSeatSchedulerInterface,
)
from vibey.infrastructure.engine.services.interfaces.seat_backlog_interface import (
    SeatBacklogInterface,
)
from vibey.infrastructure.engine.services.interfaces.seat_host_interface import SeatHostInterface


class ResidentSeatScheduler(ResidentSeatSchedulerInterface):
    """`hosts` and `models` are keyed by seat slug."""

    POLL_SECONDS = 0.05

    def __init__(
        self,
        *,
        loop_id: Loop,
        hosts: Mapping[str, SeatHostInterface],
        models: Mapping[str, str],
        default_seat: str,
        amqp: AmqpClientInterface,
        names: RunQueueNamesInterface,
        runtime: ModelRuntimeInterface,
        schedule: ResidencyScheduleInterface,
        backlog: SeatBacklogInterface,
        config: LoopConfigInterface,
        clock: ClockInterface,
        measurements: LoopMeasurementLogInterface,
        logger: LoggerInterface | None = None,
        tuner: MeasuredResidencyBoundsInterface | None = None,
    ) -> None:
        if default_seat not in hosts:
            raise ValueError(f"the default seat {default_seat} has no seat host")
        if set(models) != set(hosts):
            raise ValueError("every seat needs both a host and a model")
        self._loop_id = loop_id
        self._hosts = dict(hosts)
        self._models = dict(models)
        self._default = default_seat
        self._amqp = amqp
        self._names = names
        self._runtime = runtime
        self._schedule = schedule
        self._backlog = backlog
        self._config = config
        self._clock = clock
        self._measurements = measurements
        self._log: LoggerInterface = (
            logger if logger is not None else structlog.get_logger(__name__)
        )
        self._tuner = tuner
        self._resident = default_seat
        self._runs_since_switch = 0
        self._stopping = asyncio.Event()

    @property
    def resident_seat(self) -> str:
        return self._resident

    @property
    def resident_model(self) -> str:
        return self._models[self._resident]

    async def start(self) -> None:
        for host in self._hosts.values():
            await host.declare()
        loaded = await self._runtime.loaded()
        resident = [
            seat for seat in self._hosts if loaded is not None and self._models[seat] in loaded
        ]
        # A loaded default wins, else the first loaded seat; else the default, which also
        # covers a runtime that does not answer.
        self._resident = self._default if self._default in resident or not resident else resident[0]
        await self._hosts[self._resident].consume()
        self._log.info(
            "resident_seat_chosen",
            loop=self._loop_id.value,
            seat=self._resident,
            model=self.resident_model,
            loaded=None if loaded is None else list(loaded),
        )

    async def on_run_finished(self, seat: str) -> None:
        if seat == self._resident:
            self._runs_since_switch += 1
        await self.tick()

    async def tick(self) -> str | None:
        now = self._clock.now()
        loads: list[SeatLoad] = []
        for seat in self._hosts:
            queue = self._names.seat_queue(self._loop_id, seat)
            depth = await self._amqp.queue_depth(queue) or 0
            self._backlog.trim(seat, depth)
            wait = self._backlog.oldest_wait_seconds(seat, now)
            loads.append(SeatLoad(seat=seat, depth=depth, oldest_wait_seconds=wait))
        bounds = ResidencyBounds(
            max_wait_seconds=float(self._config.residency_max_wait_seconds),
            min_hold_runs=self._config.residency_min_hold_runs,
        )
        if self._tuner is not None:
            bounds = await self._tuner.bounds(self.resident_model, bounds)
        target = self._schedule.next_seat(
            resident=self._resident,
            resident_busy=self._hosts[self._resident].busy,
            runs_since_switch=self._runs_since_switch,
            loads=loads,
            max_wait_seconds=bounds.max_wait_seconds,
            min_hold_runs=bounds.min_hold_runs,
        )
        if target is not None:
            await self._switch(target)
        return target

    async def run_forever(self) -> None:
        while not self._stopping.is_set():
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(
                    self._stopping.wait(),
                    timeout=float(self._config.schedule_interval_seconds),
                )
            if not self._stopping.is_set():
                await self.tick()

    async def stop(self) -> None:
        self._stopping.set()

    async def _switch(self, target: str) -> None:
        previous = self._resident
        old = self._hosts[previous]
        # Cancel first, so nothing new starts on the old seat.
        await old.cancel()
        while old.busy:
            await asyncio.sleep(self.POLL_SECONDS)
        unload_ms: float | None = None
        if self._config.unload_on_switch:
            began = time.monotonic()
            unloaded = await self._runtime.unload(self._models[previous])
            unload_ms = (time.monotonic() - began) * 1000
            self._log.info(
                "resident_model_unloaded", model=self._models[previous], unloaded=unloaded
            )
        await self._hosts[target].consume()
        self._resident = target
        self._runs_since_switch = 0
        self._measurements.record(
            LoopMeasurement(
                loop_id=self._loop_id,
                subject=MeasurementSubject.SWITCH,
                at=self._clock.now(),
                seat=target,
                engine_id=None,
                model=self._models[target],
                latency_ms=unload_ms,
                outcome=f"{previous}->{target}",
            )
        )
        self._log.info(
            "resident_seat_switched",
            loop=self._loop_id.value,
            previous=previous,
            resident=target,
        )
