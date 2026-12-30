# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The loop-service engine adapter. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.engine_adapter_interface import (
    EngineAdapterInterface,
)

if TYPE_CHECKING:
    from vibey.application.engine.contracts.run_handle import RunHandle


@runtime_checkable
class ServiceEngineAdapterInterface(EngineAdapterInterface, Protocol):
    """A run started through a loop and followed on the shared worktrees volume."""

    def run_exit_code(self, handle: RunHandle) -> int | None:
        """The run's exit code, or None while it is still going or once released."""
        ...

    def run_status(self, handle: RunHandle) -> str | None: ...

    def release_diagnostics(self, handle: RunHandle) -> None:
        """Forget the run."""
        ...
