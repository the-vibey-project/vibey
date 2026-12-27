# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The loop doctor (vibey#891): the broker, each loop's router, each model's seat.

ADR-0046 §3-§4: each loop has one router and one seat host per model. sovereignloop consumes
only its resident seat (sub-doctrine 8.c), so an idle seat there is normal; paidloop has no
residency, so a declared seat with no host is a fault. Every queue reports its depth (8.g).

It only reads: no run is published, and no seat queue is declared, bound or consumed.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import timedelta
from typing import Final

from vibey.domain.engine.services.interfaces.run_queue_names_interface import (
    RunQueueNamesInterface,
)
from vibey.domain.engine.services.seat_slug import SeatSlug
from vibey.infrastructure.bootstrap.models.amqp_error import AmqpError
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.engine.models.loop_check import LoopCheck
from vibey.infrastructure.engine.models.loop_doctor_report import LoopDoctorReport
from vibey.infrastructure.engine.services.interfaces.loop_doctor_interface import (
    LoopDoctorInterface,
)
from vibey.infrastructure.engine.services.interfaces.loop_probe_client_interface import (
    LoopProbeClientInterface,
)


class LoopDoctor(LoopDoctorInterface):
    """Declared by `interfaces/loop_doctor_interface.py::LoopDoctorInterface`."""

    DEFAULT_PROBE_TIMEOUT: Final = timedelta(seconds=10)

    def __init__(
        self,
        *,
        amqp: AmqpClientInterface,
        redacted_url: str,
        queues: RunQueueNamesInterface,
        client: LoopProbeClientInterface,
        loops: Sequence[LoopCheck],
        probe_cwd: str,
        probe_timeout: timedelta = DEFAULT_PROBE_TIMEOUT,
    ) -> None:
        self._amqp = amqp
        self._redacted_url = redacted_url
        self._queues = queues
        self._client = client
        self._loops = tuple(loops)
        self._probe_cwd = probe_cwd
        self._probe_timeout = probe_timeout

    @property
    def loops(self) -> tuple[LoopCheck, ...]:
        return self._loops

    @property
    def probe_cwd(self) -> str:
        return self._probe_cwd

    async def check(self) -> LoopDoctorReport:
        lines: list[str] = []
        failed: list[str] = []
        try:
            await self._amqp.connect()
        except Exception as exc:  # noqa: BLE001 - any refusal to connect is the finding
            line = f"broker: unreachable ({exc})"
            return LoopDoctorReport((line,), (line,))
        try:
            lines.append(f"broker: ok {self._redacted_url}")
            await self._client.start()
            try:
                for check in self._loops:
                    await self._router(check, lines, failed)
                    await self._seats(check, lines, failed)
            finally:
                await self._client.stop()
        finally:
            await self._amqp.close()
        return LoopDoctorReport(tuple(lines), tuple(failed))

    async def _router(self, check: LoopCheck, lines: list[str], failed: list[str]) -> None:
        loop = check.loop_id.value
        try:
            answer = await self._client.probe(
                check.loop_id,
                ("--version",),
                cwd=self._probe_cwd,
                timeout=self._probe_timeout,
                # A paid probe is for one adapter, so it names a seat that is declared.
                engine_id=None if check.residency else check.seats[0],
            )
        except AmqpError:
            answer = None  # nothing declared the probe queue: the publish was unroutable
        if answer is None:
            waited = f"{self._probe_timeout.total_seconds():g}"
            line = f"loop {loop}: no router answered within {waited}s; {self._start(loop)}"
            lines.append(line)
            failed.append(line)
            return
        text = (answer.stdout or "").strip()
        first = text.splitlines()[0].strip()[:80] if text else ""
        cached = "" if answer.cached_at is None else f" (cached {answer.cached_at.isoformat()})"
        lines.append(f"loop {loop}: router answering ({first}){cached}")

    async def _seats(self, check: LoopCheck, lines: list[str], failed: list[str]) -> None:
        loop = check.loop_id.value
        consumed = False
        for name in check.seats:
            slug = SeatSlug().of(name)
            queue = self._queues.seat_queue(check.loop_id, slug)
            depth = await self._amqp.queue_depth(queue)
            consumers = await self._amqp.consumer_count(queue)
            seat = f"seat {loop}.{slug}"
            if depth is None or consumers is None:
                consumers = 0
                lines.append(f"{seat}: 0 waiting, 0 consumer(s) (not declared yet)")
            else:
                idle = " (not resident)" if check.residency and consumers == 0 else ""
                lines.append(f"{seat}: {depth} waiting, {consumers} consumer(s){idle}")
            consumed = consumed or consumers > 0
            fault = None
            if consumers > 1:
                fault = (
                    f"{seat}: {consumers} consumers; sub-doctrine 8.c allows a single "
                    "instance per model"
                )
            elif not check.residency and consumers == 0:
                fault = f"{seat}: no seat host; {self._start(loop)}"
            if fault is not None:
                lines.append(fault)
                failed.append(fault)
        if check.residency and not consumed:
            line = f"loop {loop}: no seat host consumes; {self._start(loop)}"
            lines.append(line)
            failed.append(line)

    @staticmethod
    def _start(loop: str) -> str:
        return f"start one with vibey loop-service --loop {loop}"
