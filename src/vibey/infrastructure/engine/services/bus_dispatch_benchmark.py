# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
import json
import time
import uuid
from pathlib import Path

from vibey.application.engine.services.interfaces.bus_port_interface import BusPortInterface
from vibey.infrastructure.engine.services.bus_dispatch_adapter import BusDispatchAdapter
from vibey.infrastructure.engine.services.interfaces.bus_dispatch_benchmark_interface import (
    BusDispatchBenchmarkInterface,
)


class BusDispatchBenchmark(BusDispatchBenchmarkInterface):
    """Measure the three bus policies, each on a transient queue of its own.

    A benchmark queue is a measurement artifact, not a job queue, so it is named outside
    the reap policy's owned namespace (`[queue.reap] owned_queue_pattern`, `^vibey\\.` by
    default): the reap verifier holds every owned queue to its policy, and a queue
    declared seconds earlier still reads 'no policy' in the broker's statistics. Each one
    is deleted once its measurement ends, whether or not the round trips succeeded, so a
    run leaves nothing on the broker.
    """

    QUEUE_PREFIX = "vibey-dispatch-benchmark."

    def __init__(
        self,
        *,
        messages: int = 8,
        hybrid_concurrency: int = 4,
        queue_prefix: str = QUEUE_PREFIX,
    ) -> None:
        if messages <= 0 or hybrid_concurrency <= 0:
            raise ValueError("messages and hybrid_concurrency must be positive")
        if not queue_prefix.strip():
            raise ValueError("queue_prefix must name the benchmark's queues")
        self._messages = messages
        self._hybrid_concurrency = hybrid_concurrency
        self._queue_prefix = queue_prefix

    async def run(self, bus: BusPortInterface) -> dict[str, object]:
        rates: dict[str, float] = {}
        for mode in ("singleton", "multiplexer", "hybrid"):
            queue = f"{self._queue_prefix}{uuid.uuid4().hex}"
            policy = BusDispatchAdapter(bus, mode, hybrid_concurrency=self._hybrid_concurrency)
            await policy.declare_queue(queue, dead_letter=False)
            try:
                started = time.perf_counter()
                await asyncio.gather(
                    *(self._round_trip(policy, queue, i) for i in range(self._messages))
                )
                rates[mode] = self._messages / max(time.perf_counter() - started, 1e-9)
            finally:
                await bus.delete_queue(queue)
        return {
            "winner": max(rates, key=rates.__getitem__),
            "rates": rates,
            "messages": self._messages,
        }

    async def _round_trip(self, bus: BusPortInterface, queue: str, index: int) -> None:
        await bus.publish(queue, {"index": index})
        while await bus.consume(queue) is None:
            await asyncio.sleep(0)

    @staticmethod
    def save(result: dict[str, object], path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
