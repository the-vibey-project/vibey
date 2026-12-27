# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Conformance` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.conformance_report import ConformanceReport
    from vibey.application.engine.services.interfaces.engine_adapter_interface import (
        EngineAdapterInterface,
    )


@runtime_checkable
class ConformanceInterface(Protocol):
    @staticmethod
    async def run_conformance(
        adapter: EngineAdapterInterface,
        *,
        capacity_fixtures: Sequence[tuple[str, dict[str, object], type[Any]]] = ...,
        trivial_worktree: str | None = ...,
        run_dir_poll_seconds: float = ...,
        verdict_poll_seconds: float = ...,
    ) -> ConformanceReport: ...
