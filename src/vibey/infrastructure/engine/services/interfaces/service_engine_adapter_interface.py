# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The loop-service engine adapter. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from vibey.application.engine.contracts.engine_event import EngineEvent
    from vibey.application.engine.contracts.run_handle import RunHandle
    from vibey.application.engine.contracts.run_spec import RunSpec


@runtime_checkable
class ServiceEngineAdapterInterface(Protocol):
    """A run started through a loop and followed on the shared worktrees volume."""

    descriptor: Any

    async def start(self, spec: RunSpec) -> RunHandle:
        """Submit the run and return once a seat has accepted it."""
        ...

    def tail(self, handle: RunHandle) -> AsyncIterator[EngineEvent]:
        """The run's events, read from its run directory."""
        ...

    def run_exit_code(self, handle: RunHandle) -> int | None:
        """The run's exit code, or None while it is still going or once released."""
        ...

    def release_diagnostics(self, handle: RunHandle) -> None:
        """Forget the run."""
        ...
