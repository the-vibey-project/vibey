# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The last real probe result for each (engine, model) pair this process has run.

In memory by design (ADR-0046 §4): a fresh process has probed nothing, so it never answers
with a pass for a model it has not reached.
"""

from __future__ import annotations

from vibey.domain.engine.models.run_result import RunResult
from vibey.infrastructure.engine.services.interfaces.probe_cache_interface import (
    ProbeCacheInterface,
)


class ProbeCache(ProbeCacheInterface):
    def __init__(self) -> None:
        self._results: dict[tuple[str, str | None], RunResult] = {}

    def ever_probed(self, engine_id: str, model: str | None) -> bool:
        return (engine_id, model) in self._results

    def get(self, engine_id: str, model: str | None) -> RunResult | None:
        return self._results.get((engine_id, model))

    def record(self, engine_id: str, model: str | None, result: RunResult) -> None:
        self._results[(engine_id, model)] = result
