# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ScriptedEngine` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.engine_event import EngineEvent
    from vibey.application.engine.contracts.preflight_result import PreflightResult
    from vibey.application.engine.contracts.run_handle import RunHandle
    from vibey.application.engine.contracts.run_spec import RunSpec
    from vibey.application.engine.contracts.snapshot_ref import SnapshotRef
    from vibey.application.engine.contracts.stop_summary import StopSummary
    from vibey.domain.engine.models.failure_class import FailureClass
    from vibey.domain.engine.services.interfaces.engine_descriptor_interface import (
        EngineDescriptorInterface,
    )


@runtime_checkable
class ScriptedEngineInterface(Protocol):
    async def preflight(self) -> PreflightResult: ...

    async def start(self, spec: RunSpec) -> RunHandle: ...

    async def tail(self, handle: RunHandle) -> AsyncIterator[EngineEvent]: ...

    async def send_prompt(self, handle: RunHandle, text: str, *, now: bool) -> None: ...

    def run_exit_code(self, handle: RunHandle) -> int | None: ...

    async def stop(self, handle: RunHandle) -> StopSummary: ...

    async def snapshot(self, handle: RunHandle) -> SnapshotRef | None: ...

    def classify(self, raw: Mapping[str, object]) -> Any: ...

    def attribute(self, exit_code: int, tail: str) -> FailureClass: ...

    @staticmethod
    def scripted_available_run(
        descriptor: EngineDescriptorInterface, base_dir: Path
    ) -> ScriptedEngineInterface: ...
