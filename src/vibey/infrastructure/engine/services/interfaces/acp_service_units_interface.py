# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AcpServiceUnits` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.unit_outcome import UnitOutcome


@runtime_checkable
class AcpServiceUnitsInterface(Protocol):
    def write(self, names: tuple[str, ...], restart: str) -> tuple[UnitOutcome, ...]: ...

    def waiting(self, name: str) -> str: ...

    def recorded(self) -> tuple[str, ...]: ...

    def remove(self, label: str) -> UnitOutcome: ...

    def label(self, name: str) -> str: ...

    def detached_hub_pid(self) -> int | None: ...

    def start_hub(self) -> bool: ...
