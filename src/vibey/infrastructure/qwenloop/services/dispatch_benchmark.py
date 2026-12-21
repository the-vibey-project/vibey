# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
import json
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any

from vibey.application.qwenloop.services.interfaces.inference_server_interface import (
    InferenceServerInterface,
)
from vibey.domain.qwenloop.contracts.chat_message import ChatMessage
from vibey.domain.qwenloop.models.server_info import ServerInfo
from vibey.infrastructure.qwenloop.models.dispatch_benchmark_result import DispatchBenchmarkResult
from vibey.infrastructure.qwenloop.services.direct_turn_dispatcher import DirectTurnDispatcher
from vibey.infrastructure.qwenloop.services.hybrid_turn_multiplexer import HybridTurnMultiplexer
from vibey.infrastructure.qwenloop.services.interfaces.dispatch_benchmark_interface import (
    DispatchBenchmarkInterface,
)
from vibey.infrastructure.qwenloop.services.rabbit_mq_turn_dispatcher import RabbitMqTurnDispatcher


class DispatchBenchmark(DispatchBenchmarkInterface):
    """Runs the same prompt workload through direct and hybrid local dispatch."""

    async def run(
        self,
        server: InferenceServerInterface,
        info: ServerInfo,
        *,
        samples: int = 3,
        concurrency: int = 2,
        rabbitmq: RabbitMqTurnDispatcher | None = None,
    ) -> DispatchBenchmarkResult:
        if samples <= 0 or concurrency <= 0:
            raise ValueError("samples and concurrency must be positive")
        messages = [ChatMessage(role="user", content="Reply with one short word.")]
        dispatchers: list[tuple[str, Any]] = [
            ("direct", DirectTurnDispatcher()),
            ("hybrid", HybridTurnMultiplexer(concurrency=concurrency)),
        ]
        if rabbitmq is not None:
            dispatchers.append(("rabbitmq", rabbitmq))

        async def one(dispatcher: Any) -> None:
            async for _ in dispatcher.dispatch(server, info, messages):
                pass

        rates: dict[str, float] = {}
        for name, dispatcher in dispatchers:
            started = time.perf_counter()
            await asyncio.gather(*(one(dispatcher) for _ in range(samples)))
            rates[name] = samples / max(time.perf_counter() - started, 1e-9)
        winner = max(rates, key=rates.__getitem__)
        return DispatchBenchmarkResult(
            winner,
            rates["direct"],
            rates["hybrid"],
            rates.get("rabbitmq"),
            samples,
            concurrency,
        )

    @staticmethod
    def save(result: DispatchBenchmarkResult, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(result), indent=2) + "\n", encoding="utf-8")

    @staticmethod
    def load(path: Path) -> str | None:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            winner = data.get("winner")
        except (OSError, ValueError, TypeError):
            return None
        return winner if winner in {"direct", "hybrid", "rabbitmq"} else None
