# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.engine_event import EngineEvent
    from vibey.application.engine.contracts.preflight_result import PreflightResult
    from vibey.application.engine.contracts.run_handle import RunHandle
    from vibey.application.engine.contracts.run_spec import RunSpec
    from vibey.application.engine.contracts.snapshot_ref import SnapshotRef
    from vibey.application.engine.contracts.stop_summary import StopSummary
    from vibey.domain.engine.models.engine_capacity import EngineCapacity
    from vibey.domain.engine.models.failure_class import FailureClass


@runtime_checkable
class EngineAdapterInterface(Protocol):
    """infrastructure/engines/ -- the only place vendor CLI shapes exist."""

    descriptor: Any

    async def preflight(self) -> PreflightResult:
        """Runs `<engine> doctor`; classifies auth + availability."""
        ...

    async def start(self, spec: RunSpec) -> RunHandle:
        """Builds argv from descriptor.effort_projection + isolation flags,
        spawns the runner, returns a handle over its run directory."""
        ...

    def tail(self, handle: RunHandle) -> AsyncIterator[EngineEvent]:
        """Streams the runner's events.jsonl, translated into vibey's own
        event vocabulary."""
        ...

    async def send_prompt(self, handle: RunHandle, text: str, *, now: bool) -> None:
        """Writes the runner's control-plane inbox (prompt --now / --at-break)."""
        ...

    async def stop(self, handle: RunHandle) -> StopSummary:
        """Soft-stops the run; collects stop-summary.md and the final
        snapshot."""
        ...

    async def snapshot(self, handle: RunHandle) -> SnapshotRef | None: ...

    def classify(self, raw: Mapping[str, object]) -> EngineCapacity.CapacityState:
        """Vendor error shape -> vibey's capacity ADT."""
        ...

    def attribute(self, exit_code: int, tail: str) -> FailureClass: ...
