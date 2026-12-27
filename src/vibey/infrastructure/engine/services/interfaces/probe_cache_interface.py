# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The probe cache seam. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.run_result import RunResult


@runtime_checkable
class ProbeCacheInterface(Protocol):
    """The last real probe result per (engine, model)."""

    def ever_probed(self, engine_id: str, model: str | None) -> bool:
        """Whether this pair has ever really run."""
        ...

    def get(self, engine_id: str, model: str | None) -> RunResult | None:
        """The last real result, if any."""
        ...

    def record(self, engine_id: str, model: str | None, result: RunResult) -> None:
        """Keep a real result."""
        ...
