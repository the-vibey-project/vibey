# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ServiceLoader` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.unit_outcome import UnitOutcome


@runtime_checkable
class ServiceLoaderInterface(Protocol):
    def refused(self) -> str: ...

    def available(self) -> bool: ...

    def state(self, label: str) -> str: ...

    def load(self, label: str, unit: str) -> UnitOutcome: ...

    def restart(self, label: str) -> UnitOutcome: ...

    def unload(self, label: str) -> UnitOutcome: ...

    def forget_unit_files(self) -> UnitOutcome: ...

    def unload_commands(self, labels: Sequence[str]) -> tuple[str, ...]: ...

    def domain(self) -> str: ...
