# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DispatchBenchmark` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.qwenloop.services.interfaces.inference_server_interface import (
        InferenceServerInterface,
    )
    from vibey.domain.qwenloop.models.server_info import ServerInfo
    from vibey.infrastructure.qwenloop.models.dispatch_benchmark_result import (
        DispatchBenchmarkResult,
    )


@runtime_checkable
class DispatchBenchmarkInterface(Protocol):
    async def run(
        self,
        server: InferenceServerInterface,
        info: ServerInfo,
        *,
        samples: int = ...,
        concurrency: int = ...,
        rabbitmq: Any = ...,
    ) -> DispatchBenchmarkResult: ...

    @staticmethod
    def save(result: DispatchBenchmarkResult, path: Path) -> None: ...

    @staticmethod
    def load(path: Path) -> str | None: ...
