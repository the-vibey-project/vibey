# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ProviderBenchmarkExecutor` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.engine_adapter_interface import (
        EngineAdapterInterface,
    )
    from vibey.infrastructure.engine.models.provider_benchmark_result import ProviderBenchmarkResult


@runtime_checkable
class ProviderBenchmarkExecutorInterface(Protocol):
    async def run(
        self, adapter: EngineAdapterInterface, worktree: Path
    ) -> ProviderBenchmarkResult: ...
