# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ModelBench` offers: interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.qwenloop.models.bench_result import BenchResult
    from vibey.domain.qwenloop.models.bench_script import BenchScript
    from vibey.domain.qwenloop.models.server_info import ServerInfo


@runtime_checkable
class ModelBenchInterface(Protocol):
    async def run(self, info: ServerInfo, script: BenchScript, *, turns: int = 10) -> BenchResult:
        """`turns` timed turns of `script` against the server `info` describes."""
        ...

    def summary(self, result: BenchResult) -> dict[str, object]:
        """The totals and means of `result`, with its method."""
        ...
