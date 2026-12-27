# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A surface lane's measurements, live (sub-doctrine 8.g, ADR-0047 §10, §15).

Each operation is logged with its waiting and service time, never an argument or a result.
Each flush logs the interval's throughput, percentiles and queue state. A queue that cannot
be inspected is reported as unknown, never as empty.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.domain.engine.contracts.surface_request import SurfaceRequest
from vibey.domain.engine.models.reply_status import ReplyStatus
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.engine.models.operation_outcome import OperationOutcome
from vibey.infrastructure.engine.services.elapsed_milliseconds import ElapsedMilliseconds
from vibey.infrastructure.engine.services.interfaces.cache_lane_handler_interface import (
    CacheLaneHandlerInterface,
)
from vibey.infrastructure.engine.services.interfaces.latency_recorder_interface import (
    LatencyRecorderInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_lane_meter_interface import (
    SurfaceLaneMeterInterface,
)
from vibey.infrastructure.engine.services.latency_recorder import LatencyRecorder


class SurfaceLaneMeter(SurfaceLaneMeterInterface):
    """One event loop owns it."""

    def __init__(
        self,
        *,
        surface: SurfaceName,
        instance: str,
        logger: LoggerInterface,
        clock: ClockInterface,
        latency: LatencyRecorderInterface | None = None,
        reads: frozenset[str] = frozenset(),
    ) -> None:
        self._surface = surface
        self._instance = instance
        self._logger = logger
        self._clock = clock
        self._latency = latency or LatencyRecorder()
        self._elapsed = ElapsedMilliseconds()
        # The operations that are reads, and their service times not yet taken for retuning.
        self._reads = reads
        self._read_seconds: list[float] = []
        self._reset()

    def observe(self, request: SurfaceRequest, outcome: OperationOutcome) -> None:
        wait_ms = self._elapsed.between(request.requested_at, outcome.started_at)
        service_ms = self._elapsed.between(outcome.started_at, outcome.finished_at)
        self._logger.info(
            "surface.operation",
            surface=self._surface.value,
            operation=request.operation,
            status=outcome.status.value,
            attempts=outcome.attempts,
            replayed=outcome.replayed,
            instance=self._instance,
            wait_ms=wait_ms,
            service_ms=service_ms,
        )
        self._statuses[outcome.status.value] += 1
        if wait_ms is not None:
            self._waits.append(wait_ms)
        if service_ms is not None:
            self._services.append(service_ms)
            if request.operation in self._reads:
                self._read_seconds.append(service_ms / 1000)
            self._latency.record(
                f"surface.{self._surface.value}.{request.operation}",
                service_ms / 1000,
                error=outcome.status not in (ReplyStatus.OK, ReplyStatus.NOT_FOUND),
            )

    def take_read_latencies(self) -> tuple[float, ...]:
        """The read service times, in seconds, seen since the last call."""
        taken, self._read_seconds = tuple(self._read_seconds), []
        return taken

    def observe_malformed(self) -> None:
        self._malformed += 1

    async def flush(
        self,
        client: AmqpClientInterface,
        queues: Mapping[str, str],
        cache: CacheLaneHandlerInterface | None = None,
    ) -> Mapping[str, object]:
        # Every await comes first. From here down nothing yields, so an operation observed
        # during the inspection is counted in exactly one interval.
        states: dict[str, object] = {}
        for label, queue in queues.items():
            depth, consumers = await self._inspect(client, queue)
            states[f"{label}_depth"] = depth
            states[f"{label}_consumers"] = consumers
        seconds = (self._clock.now() - self._since).total_seconds()
        operations = sum(self._statuses.values())
        measured: dict[str, object] = {
            "surface": self._surface.value,
            "instance": self._instance,
            "interval_seconds": seconds,
            "operations": operations,
            "by_status": dict(self._statuses),
            "malformed": self._malformed,
            "throughput_per_second": operations / seconds if seconds > 0 else None,
        }
        for name, samples in (("wait_ms", self._waits), ("service_ms", self._services)):
            ordered = sorted(samples)
            for percent in (50, 95, 99):
                measured[f"{name}_p{percent}"] = self._nearest_rank(ordered, percent)
        measured.update(states)
        if cache is not None:
            stats = cache.stats()
            cache.reset_stats()
            measured["memo_hits"] = stats.memo_hits
            measured["memo_misses"] = stats.memo_misses
            measured["batches"] = stats.batches
            measured["batched_reads"] = stats.batched_reads
        self._reset()
        self._logger.info("surface.lane.measured", **measured)
        return measured

    def _reset(self) -> None:
        self._since = self._clock.now()
        self._statuses: Counter[str] = Counter()
        self._malformed = 0
        self._waits: list[int] = []
        self._services: list[int] = []

    async def _inspect(
        self, client: AmqpClientInterface, queue: str
    ) -> tuple[int | None, int | None]:
        try:
            return await client.queue_depth(queue), await client.consumer_count(queue)
        except Exception as exc:
            # The type only: a broker's message can carry its URL.
            self._logger.warning(
                "surface.lane.queue_uninspectable",
                surface=self._surface.value,
                queue=queue,
                error=type(exc).__name__,
            )
            return None, None

    def _nearest_rank(self, ordered: Sequence[int], percent: int) -> int | None:
        if not ordered:
            return None
        # ceil(percent/100 * n), in integers so no float lands on the wrong side.
        return ordered[(percent * len(ordered) + 99) // 100 - 1]
