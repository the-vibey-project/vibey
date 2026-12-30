# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.engine_adapter_interface import (
    EngineAdapterInterface,
)

if TYPE_CHECKING:
    from vibey.application.engine.contracts.run_handle import RunHandle


@runtime_checkable
class LoopProcessAdapterInterface(EngineAdapterInterface, Protocol):
    @property
    def help_text(self) -> str | None: ...

    def run_exit_code(self, handle: RunHandle) -> int | None: ...

    def diagnostic_tail(self, handle: RunHandle) -> str: ...

    def run_status(self, handle: RunHandle) -> str | None: ...

    def release_diagnostics(self, handle: RunHandle) -> None: ...
