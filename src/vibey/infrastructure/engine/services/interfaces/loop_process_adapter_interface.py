# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.engine_adapter_interface import (
    EngineAdapterInterface,
)


@runtime_checkable
class LoopProcessAdapterInterface(EngineAdapterInterface, Protocol):
    @property
    def help_text(self) -> str | None: ...

    def run_exit_code(self, handle: object) -> int | None: ...

    def diagnostic_tail(self, handle: object) -> str: ...

    def release_diagnostics(self, handle: object) -> None: ...
