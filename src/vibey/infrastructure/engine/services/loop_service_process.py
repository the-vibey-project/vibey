# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""ADR-0046 §11's three deployment roles, one process each (sub-doctrine 8.c).

Forwarding, dead letters and probes run in the router's process (D5). Residency switching runs
only in `all`, the one role holding more than one seat (D6). This orchestrates pieces inside one
process; it supervises no other process.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping

import structlog

from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.infrastructure.engine.models.loop_service_role import LoopServiceRole
from vibey.infrastructure.engine.services.interfaces.control_consumer_interface import (
    ControlConsumerInterface,
)
from vibey.infrastructure.engine.services.interfaces.dead_letter_replier_interface import (
    DeadLetterReplierInterface,
)
from vibey.infrastructure.engine.services.interfaces.loop_router_interface import (
    LoopRouterInterface,
)
from vibey.infrastructure.engine.services.interfaces.loop_service_process_interface import (
    LoopServiceProcessInterface,
)
from vibey.infrastructure.engine.services.interfaces.probe_consumer_interface import (
    ProbeConsumerInterface,
)
from vibey.infrastructure.engine.services.interfaces.resident_seat_scheduler_interface import (
    ResidentSeatSchedulerInterface,
)
from vibey.infrastructure.engine.services.interfaces.seat_host_interface import SeatHostInterface


class LoopServiceProcess(LoopServiceProcessInterface):
    """Starts, runs and drains the components one role requires, and no others."""

    def __init__(
        self,
        *,
        role: LoopServiceRole,
        router: LoopRouterInterface | None,
        dead_letters: DeadLetterReplierInterface | None,
        control: ControlConsumerInterface | None,
        probes: ProbeConsumerInterface | None,
        scheduler: ResidentSeatSchedulerInterface | None,
        seats: Mapping[str, SeatHostInterface],
        logger: LoggerInterface | None = None,
    ) -> None:
        hosted = (router, dead_letters, control, probes)
        if role is LoopServiceRole.ALL:
            if None in hosted or scheduler is None or not seats:
                raise ValueError(
                    "--role all needs a router, its control/dead-letter/probe consumers, "
                    "a resident schedule and at least one seat"
                )
        elif role is LoopServiceRole.ROUTER:
            if None in hosted or scheduler is not None or seats:
                raise ValueError(
                    "--role router needs a router and its control/dead-letter/probe "
                    "consumers, and no seat or scheduler"
                )
        elif len(seats) != 1 or scheduler is not None or any(c is not None for c in hosted):
            raise ValueError(
                "--role seat needs exactly one seat host, and no router, scheduler or "
                "control consumer"
            )
        self._role = role
        self._router = router
        self._dead_letters = dead_letters
        self._control = control
        self._probes = probes
        self._scheduler = scheduler
        self._seats = seats
        self._log: LoggerInterface = (
            logger if logger is not None else structlog.get_logger(__name__)
        )
        self._stopping = asyncio.Event()

    async def start(self) -> None:
        for host in self._seats.values():
            await host.declare()
        if self._router is not None:
            await self._router.start()
        if self._scheduler is not None:
            # The scheduler alone decides which seat consumes.
            await self._scheduler.start()
        elif self._role is LoopServiceRole.SEAT:
            for host in self._seats.values():
                await host.consume()
        for consumer in (self._dead_letters, self._control, self._probes):
            if consumer is not None:
                await consumer.start()
        self._log.info("loop_service_started", role=self._role.value, seats=list(self._seats))

    async def run_forever(self) -> None:
        if self._scheduler is not None:
            await self._scheduler.run_forever()
        else:
            await self._stopping.wait()

    async def stop(self, grace_seconds: float) -> None:
        if self._scheduler is not None:
            await self._scheduler.stop()
        for consumer in (self._probes, self._control, self._dead_letters):
            if consumer is not None:
                await consumer.stop()
        if self._router is not None:
            await self._router.stop()
        # Every host, not only the resident one: a switch may have left one mid-cancel.
        for host in self._seats.values():
            await host.stop(grace_seconds)
        self._stopping.set()
        self._log.info("loop_service_stopped", role=self._role.value)
