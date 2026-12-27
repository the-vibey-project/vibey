# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from contextlib import AbstractAsyncContextManager
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.cli.engine.models.gate_readers import GateReaders


@runtime_checkable
class GateReadersOpenerInterface(Protocol):
    """Opens the open-gate and project readers `vibey doctor` counts from."""

    def open(self, dsn: str) -> AbstractAsyncContextManager[GateReaders]: ...
